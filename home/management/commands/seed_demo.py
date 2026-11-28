"""灌入演示数据：栏目、文章、图库照片、演示账号。

用法（在 blog 项目根目录）：
    python manage.py seed_demo
    python manage.py seed_demo --reset     # 先清空本命令创建的内容再重建
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from home.models import Article, Category, Photo

User = get_user_model()

CATEGORIES = [
    ('新闻', 'news', '正在发生的事，以及它背后的细节。', 1),
    ('文化', 'culture', '书、电影、旧物，和它们留下的余味。', 2),
    ('影像', 'image', '照片是备忘录：光、街角、天气。', 3),
    ('生活', 'life', '菜市场、通勤、一个人的晚饭。', 4),
    ('随笔', 'essay', '没归好类的想法，先放在这里。', 5),
]

ARTICLES = [
    {
        'title': '镜头里的城市：三次清晨的等待',
        'slug': 'morning-city-three-walks',
        'category': 'image',
        'summary': '同一个路口，六点、六点半、七点，光线把街道换成了三种性格。',
        'cover': 'img/cover-1.svg',
        'tags': '摄影,城市,清晨',
        'featured': True,
        'views': 1280,
        'days': 1,
        'content': """第一次去拍那个路口，是六点。天还没完全亮，早点摊的蒸汽在路灯下像一层薄薄的雾，行人都走得很快，没有人抬头。我站在马路对面，等了大概二十分钟，才等到一个骑车的人穿过那片蒸汽。

第二次是六点半。太阳从楼缝里出来，光沿着墙面往下走，把卷帘门上的字一个一个照亮。同样是那条街，忽然有了温度，连垃圾桶看起来都不那么难看。

第三次是七点。人多了，车也多了，路口开始堵。前两次拍到的安静被稀释掉，但我反而觉得这才是它真正的样子——一个每天都要被使用、被抱怨、被路过的地方。

摄影教会我的事很简单：不要只去一次。同一个地方，换个时间，就是另一个故事。""",
    },
    {
        'title': '把照片洗出来之后',
        'slug': 'printed-photos',
        'category': 'image',
        'summary': '在屏幕上看了三年的照片，洗成 6 寸之后突然变得陌生。',
        'cover': 'img/cover-2.svg',
        'tags': '摄影,相片,记忆',
        'views': 460,
        'days': 4,
        'content': """上个月把手机里的一批照片洗了出来，一共三十六张，装在纸袋里带回家。

第一反应是失望：屏幕上看很通透的颜色，纸上变得有点闷；那些被我裁掉一半的构图，重新看又显得空。可翻到第二遍的时候，感觉变了——有几张原本排在相册最末尾、根本没被点开过的，反而在纸上站住了。

照片洗出来之后，观看的方式也变了。你不用滑动，不用放大，不用担心下一秒被别的图片顶走。它就在那里，你可以把它放在桌上，隔一会儿再看一眼。

我想这就是「慢」的价值：不是效率变低，而是允许一些东西停留得久一点。""",
    },
    {
        'title': '新闻不只是速度：一条社区新闻的采访笔记',
        'slug': 'community-news-notes',
        'category': 'news',
        'summary': '一条看起来很小的社区新闻，我跑了四趟，问了十一个人。',
        'cover': 'img/cover-3.svg',
        'tags': '新闻,采访,社区',
        'views': 890,
        'days': 6,
        'content': """一开始我以为这是一条两小时能写完的稿子：小区门口的一条路要改造，居民有意见。

第一趟去，只遇到两位愿意说话的住户，说的都是「不方便」。第二趟我换了时间，傍晚去，碰到了接孩子放学的家长，才知道真正的问题是上下学那半小时——施工围挡把唯一的人行道占了。

第三趟我找到了施工方的现场负责人。他拿出一张图，说方案里其实留了一条临时通道，但被旁边商铺的货箱挡住了。第四趟我回去核实，商铺老板说货箱是「临时放一下」，一放放了三个月。

这条稿子最后没有用「谁对谁错」来写，而是把四趟看到的东西按时间摆出来。读者的反馈比预想的多，因为很多人都走过那条路。

新闻的价值可能不在于比谁快，而在于愿不愿意多跑一趟，把「不方便」这三个字拆开。""",
    },
    {
        'title': '城市更新里的旧市场',
        'slug': 'old-market-renewal',
        'category': 'news',
        'summary': '改造通知贴出来的第七天，摊主们开始自己想办法。',
        'cover': 'img/cover-4.svg',
        'tags': '新闻,城市,市场',
        'views': 620,
        'days': 9,
        'content': """市场门口的改造通知是周一贴出来的，白纸黑字，写着「为期三个月」。

我连着去了三天。第一天，摊主们在讨论补偿；第二天，有人开始把货往隔壁巷子里搬；第三天，巷子口已经摆出了十几张折叠桌，生意照做，只是位置换了。

管理方的说法是，改造期间会设置临时疏导点，但具体位置要等通知。摊主们的说法是，等不起——菜不等人。

这种时候，新闻里常见的词是「阵痛」。可对每天要卖出两百斤青菜的人来说，阵痛是个太轻的词。

我把三天的记录整理成时间线，尽量不加形容词。有些事不需要修辞，把发生过的顺序写清楚就够了。""",
    },
    {
        'title': '一份地方报纸的改版实验',
        'slug': 'local-paper-redesign',
        'category': 'news',
        'summary': '版面从十二版减到八版，他们把省下的力气用在了深度报道上。',
        'cover': 'img/cover-5.svg',
        'tags': '新闻,媒体,报纸',
        'views': 380,
        'days': 13,
        'content': """一家市级报纸上个月改版，最明显的变化是变薄了。

编辑部的解释是：与其每天填满十二个版，不如把八个版做得更耐读。他们把原来的「综合新闻」拆成两块，一块做本地调查，一块做服务性信息，剩下的版面留给长稿。

改版后的第一期，头版是一篇关于老旧小区加装电梯的稿子，占了整整两个版，采访了业主、施工方和街道办。这样的稿子在以前的版面上，大概会被压到一千字。

当然，风险也明显：版面少了，广告位跟着少，收入压力更大。编辑说，这是一次「用质量换时间」的实验，能不能成，要看半年后的订阅数据。

我把这件事记下来，是因为它很小，但很具体——媒体转型这件事，最后都要落在「一个版放什么」这样的决定上。""",
    },
    {
        'title': '重读《看不见的城市》',
        'slug': 'invisible-cities-reread',
        'category': 'culture',
        'summary': '十年前读它是旅行指南，现在读它像一本关于记忆的说明书。',
        'cover': 'img/cover-6.svg',
        'tags': '阅读,卡尔维诺,城市',
        'featured': True,
        'views': 1520,
        'days': 2,
        'content': """第一次读《看不见的城市》是在大学，把它当成一本想象力的旅行指南：每一座城市都奇怪、漂亮、可以随口讲给别人听。

这次重读，记住的却是另一类段落：城市与记忆、城市与欲望、城市与名字。马可·波罗描述的城市越具体，越像是在说同一座城市——他出发的那座。

卡尔维诺写的是：我们描述远方，其实一直在描述自己待过的地方。十年前我读不懂这句话，因为那时还没有一座城市真正属于我。

重读的乐趣就在这里：书没变，变的是读它的人。你会在某一段停下来，发现它说中了这几年的某件事——那种被说中的感觉，比第一次读到的新鲜感更持久。

如果你也有一本十年前读过的书，不妨翻出来。不是为了怀旧，是为了看看自己走到了哪里。""",
    },
    {
        'title': '旧书店的黄昏',
        'slug': 'secondhand-bookstore-dusk',
        'category': 'culture',
        'summary': '老板说，现在来买书的人，一半是为了拍照。',
        'cover': 'img/cover-1.svg',
        'tags': '文化,书店,旧书',
        'views': 640,
        'days': 8,
        'content': """那家旧书店在一条巷子的尽头，门口堆着一摞摞过期杂志，最上面那本的封面已经晒褪了色。

老板六十多岁，说这店开了二十七年。他记得每一排架子上大概有什么，但不再记得价格。

我问他生意怎么样。他说，现在来的人一半是拍照的，拍完就走；另一半是来找绝版书的，很客气，但很少。

「书这东西，」他说，「你卖它，它就不值钱；你留着它，它就还是书。」

我在店里待了一个多小时，买了一本 1983 年的散文集，八块钱。出门的时候天已经暗了，老板把门口的灯打开，那盏灯照着一摞没人翻的杂志。

我后来想，可能很多城市里都有这样一家店：它不解决问题，只是让一个地方看起来还留有退路。""",
    },
    {
        'title': '方言里的乡愁',
        'slug': 'dialect-nostalgia',
        'category': 'culture',
        'summary': '奶奶打电话时说的那几句土话，普通话里找不到对应的词。',
        'cover': 'img/cover-3.svg',
        'tags': '文化,方言,故乡',
        'views': 720,
        'days': 15,
        'content': """奶奶打电话来，第一句总是同一个音，我至今不知道怎么写。意思是「你吃了吗」，但又不完全是——它带着一点责备，一点心疼，只有在那个语境里才成立。

普通话把很多这样的词压平了。你可以说「注意身体」「早点休息」，意思都对，但语气里的那层东西没了。

方言的好处是精确。下雨前那种闷，我们那儿有个单独的词；形容一个人话多但不烦人，也有一个词。普通话没有，你只能用两句话去解释，解释完就不像了。

我这两年回家，会有意识地录一些家里人说话的片段。不是为了研究，只是怕以后想不起来那个音。""",
    },
    {
        'title': '周末在菜市场',
        'slug': 'weekend-market',
        'category': 'life',
        'summary': '九点半的菜市场，比任何餐厅都诚实。',
        'cover': 'img/cover-4.svg',
        'tags': '生活,菜市场,周末',
        'views': 520,
        'days': 3,
        'content': """周末去菜市场，通常九点半到。这个时间，最早的一批人已经买完走了，摊主开始收拾摊前的碎叶子，剩下的是不着急的人。

卖鱼的大姐认得我，因为我总买同一种鱼。她会说「今天这个肥」，然后把鱼翻过来给我看肚子。我一般不看，但会点头。

菜市场有一个好处：所有的价格都写在牌子上，或者可以直接问。你不需要猜，也不会被「套餐」绕进去。

我买东西的习惯是在这里养成的——先看，再问，最后才掏钱。这个顺序在城市里其他地方经常反过来。

拎着两袋菜走出来，太阳已经很高了。这大概是我一周里最像生活的两个小时。""",
    },
    {
        'title': '一个人的晚饭',
        'slug': 'dinner-alone',
        'category': 'life',
        'summary': '做饭这件事，一个人吃的时候反而更认真。',
        'cover': 'img/cover-5.svg',
        'tags': '生活,做饭,独处',
        'views': 470,
        'days': 11,
        'content': """一个人吃饭，最容易糊弄：下碗面，或者干脆点外卖。

但我发现自己一个人的时候反而更愿意做饭。原因很实际——不用配合别人的口味，也不用赶时间。想吃什么就做什么，盐放多放少都自己负责。

常做的是一菜一汤：青菜炒得脆一点，汤煮得淡一点。锅小，火候好控制，二十分钟能上桌。

吃饭的时候不看手机，这是今年给自己定的规矩。刚开始很难，后来习惯了，会发现一顿饭其实有很多声音：油还在响、窗外有人在说话、筷子碰到碗沿。

一个人吃饭不等于孤独，它更像一种练习：练习把注意力放回自己身上。""",
    },
    {
        'title': '为什么我开始慢慢写',
        'slug': 'why-i-write-slowly',
        'category': 'essay',
        'summary': '写得慢，不是因为没时间，是因为想少说一点废话。',
        'cover': 'img/cover-6.svg',
        'tags': '随笔,写作,节奏',
        'views': 830,
        'days': 5,
        'content': """以前写东西很快。想到一个句子，顺着往下推，半小时能写一千字。发出去，第二天自己都不想再看。

后来开始慢下来。慢的原因不是没时间，而是发现：快的时候，写的大多是自己已经知道的句子。它们通顺、正确、没有风险，但也没有带来任何新东西。

现在我给自己定了两个笨办法：一是写完放一晚再看，二是每篇必须留一句「不太好写」的话。前一条治的是自我陶醉，后一条治的是安全。

效果是产量掉了三分之二。但半年下来，能拿出来重读的篇数反而变多了。

这大概就是「慢」的实际含义：不是拖延，而是把力气用在真正难的那一小段上。""",
    },
    {
        'title': '关于「记录」这件事',
        'slug': 'about-recording',
        'category': 'essay',
        'summary': '记录不是为了证明发生过，而是为了以后还能回去。',
        'cover': 'img/cover-2.svg',
        'tags': '随笔,记录,时间',
        'views': 560,
        'days': 18,
        'content': """我有一本用了六年的笔记本，前面几页写得很满，后面越写越稀。

翻的时候发现，记得最清楚的不是大事，是一些很小的场景：某天下班路上闻到的桂花，某次开会前窗外的一阵风。它们当时都不重要，现在却是那一年唯一还能被想起的东西。

所以记录这件事，可能不是为了「留证据」。证据是给别人的，记录是给自己的——它让你在几年后还有一条路可以走回去。

这也是我做这个博客的原因之一。文章会旧，照片会褪色，但只要还在这儿，就还能翻。

如果你也想开始，建议从最小的事写起：今天吃了什么，路上看到了什么。写得难看没关系，先让它存在。""",
    },
]

PHOTOS = [
    ('清晨六点的巷口', 'img/photo-1.svg', 'image', '光刚好落在卷帘门上'),
    ('雨后的玻璃窗', 'img/photo-2.svg', 'image', '水痕把街景切成了几块'),
    ('菜市场的灯', 'img/photo-3.svg', 'life', '九点半，人开始散了'),
    ('旧书店的一角', 'img/photo-4.svg', 'culture', '过期的杂志堆到腰那么高'),
    ('桥下的光', 'img/photo-5.svg', 'image', '下午四点，水面反光'),
    ('午后的影子', 'img/photo-6.svg', 'image', '墙比人更早进入夏天'),
    ('车站等车的人', 'img/photo-7.svg', 'life', '每个人都在看手机'),
    ('窗台上的植物', 'img/photo-8.svg', 'life', '第七天，终于发芽'),
    ('夜里的招牌', 'img/photo-9.svg', 'culture', '关了门的店，灯还亮着'),
]


class Command(BaseCommand):
    help = '灌入栏目、示例文章、图库照片和演示账号'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='先删除已有示例数据')

    def handle(self, *args, **options):
        if options['reset']:
            Article.objects.all().delete()
            Photo.objects.all().delete()
            Category.objects.all().delete()
            self.stdout.write(self.style.WARNING('已清空栏目、文章、照片'))

        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={'email': 'admin@example.com', 'is_staff': True, 'is_superuser': True},
        )
        if created:
            admin_user.set_password('admin123456')
            admin_user.save()
            self.stdout.write(self.style.SUCCESS('已创建演示账号 admin / admin123456'))

        editor, _ = User.objects.get_or_create(
            username='kuang',
            defaults={'email': 'kuang@example.com'},
        )

        cat_map = {}
        for name, slug, intro, order in CATEGORIES:
            cat, _ = Category.objects.update_or_create(
                slug=slug, defaults={'name': name, 'intro': intro, 'order': order}
            )
            cat_map[slug] = cat

        now = timezone.now()
        for item in ARTICLES:
            Article.objects.update_or_create(
                slug=item['slug'],
                defaults={
                    'title': item['title'],
                    'category': cat_map[item['category']],
                    'summary': item['summary'],
                    'content': item['content'].strip(),
                    'cover': item['cover'],
                    'tags': item['tags'],
                    'author': editor,
                    'is_featured': item.get('featured', False),
                    'views': item['views'],
                    'created_at': now - timedelta(days=item['days']),
                },
            )

        for index, (title, image, cat_slug, description) in enumerate(PHOTOS, start=1):
            Photo.objects.update_or_create(
                title=title,
                defaults={
                    'image': image,
                    'category': cat_map[cat_slug],
                    'description': description,
                    'order': index,
                },
            )

        self.stdout.write(self.style.SUCCESS(
            f'完成：{Category.objects.count()} 个栏目 / '
            f'{Article.objects.count()} 篇文章 / {Photo.objects.count()} 张照片'
        ))
        self.stdout.write('后台地址：http://127.0.0.1:8000/admin/ （admin / admin123456）')
