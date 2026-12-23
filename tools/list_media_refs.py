import os, sys, django
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "blog.settings")
django.setup()

from home.models import Article, Submission, Photo, CarouselSlide, CarouselImage
from mall.models import Product, ProductImage

refs = set()
for a in Article.objects.all():
    if a.cover_image: refs.add(a.cover_image.name)
for p in Photo.objects.all():
    if p.image: refs.add(p.image.name)
for s in Submission.objects.all():
    if s.cover_image: refs.add(s.cover_image.name)
for c in CarouselImage.objects.all():
    if c.image: refs.add(c.image.name)
for p in Product.objects.all():
    if p.image: refs.add(p.image.name)
for pi in ProductImage.objects.all():
    if pi.image: refs.add(pi.image.name)

for r in sorted(refs):
    print(r)
