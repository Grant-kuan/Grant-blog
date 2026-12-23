import email
import poplib
import re
import ssl
from email.header import decode_header, make_header
from email.utils import parseaddr, parsedate_to_datetime

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from mall.models import ContactMessage


def _decode_header(value):
    if not value:
        return ''
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return value


def _strip_html(html):
    text = re.sub(r'<script[\s\S]*?</script>', '', html, flags=re.I)
    text = re.sub(r'<style[\s\S]*?</style>', '', text, flags=re.I)
    text = re.sub(r'<[^>]+>', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def _extract_body(msg):
    plain = ''
    html = ''
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or 'utf-8'
            text = payload.decode(charset, errors='replace')
            if ctype == 'text/plain' and not plain:
                plain = text
            elif ctype == 'text/html' and not html:
                html = text
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or 'utf-8'
            plain = payload.decode(charset, errors='replace')
    if plain.strip():
        return plain.strip()
    return _strip_html(html)



def _thread_refs(msg):
    """提取邮件头中引用的 Message-ID（In-Reply-To / References）。"""
    refs = []
    for header in ('In-Reply-To', 'References'):
        value = msg.get(header)
        if value:
            refs += [x.strip() for x in re.findall(r'<[^>]+>|\S+', value)]
    return refs


def _normalize_subject(subject):
    return re.sub(r'^(re|fw|fwd)\s*:\s*', '', subject or '', flags=re.I).strip()

def _parse_date(raw):
    if not raw:
        return None
    try:
        dt = parsedate_to_datetime(raw)
        if dt is not None and timezone.is_naive(dt):
            dt = timezone.make_aware(dt, timezone.get_current_timezone())
        return dt
    except Exception:
        return None


class Command(BaseCommand):
    help = '通过 POP3 拉取顾客来信入库，按 Message-ID 去重，不从服务器删除邮件。'

    def handle(self, *args, **options):
        if getattr(settings, 'EMAIL_POP3_USE_SSL', True):
            pop = poplib.POP3_SSL(
                settings.EMAIL_POP3_HOST, settings.EMAIL_POP3_PORT,
                context=ssl.create_default_context(), timeout=20,
            )
        else:
            pop = poplib.POP3(
                settings.EMAIL_POP3_HOST, settings.EMAIL_POP3_PORT, timeout=20,
            )
        pop.user(settings.EMAIL_POP3_USER)
        pop.pass_(settings.EMAIL_POP3_PASSWORD)

        count, _ = pop.stat()
        self.stdout.write(f'信箱共 {count} 封邮件，开始拉取……')

        existing = set(ContactMessage.objects.values_list('message_id', flat=True))
        added = 0

        for i in range(1, count + 1):
            lines = pop.retr(i)[1]
            msg = email.message_from_bytes(b'\n'.join(lines))

            message_id = (msg.get('Message-ID') or '').strip()
            if not message_id:
                message_id = f'pop3-{settings.EMAIL_POP3_USER}-{i}-{count}'
            if message_id in existing:
                continue

            sender_raw = _decode_header(msg.get('From', ''))
            sender_name, sender_email = parseaddr(sender_raw)
            sender_domain = sender_email.split('@')[-1].lower() if sender_email else ''
            ignored = getattr(settings, 'MAILBOX_IGNORE_DOMAINS', [])
            if sender_domain in [d.lower() for d in ignored]:
                continue
            subject = _decode_header(msg.get('Subject', ''))
            body = _extract_body(msg)
            is_code_mail = subject.startswith('【个人商城】邮箱验证码') or (
                '您的验证码是' in body and '5 分钟内有效' in body
            )
            if is_code_mail:
                continue
            received_at = _parse_date(msg.get('Date'))

            parent = None
            for ref in _thread_refs(msg):
                parent = ContactMessage.objects.filter(message_id=ref).first()
                if parent:
                    break
            if parent is None and sender_email:
                parent = (ContactMessage.objects
                          .filter(sender_email__iexact=sender_email,
                                  subject__iexact=_normalize_subject(subject))
                          .order_by('-received_at').first())

            ContactMessage.objects.create(
                message_id=message_id,
                sender_email=sender_email or sender_raw,
                sender_name=sender_name,
                subject=subject,
                body=body,
                parent=parent,
                received_at=received_at,
            )
            existing.add(message_id)
            added += 1

        pop.quit()
        self.stdout.write(self.style.SUCCESS(f'拉取完成，新增 {added} 封来信。'))
