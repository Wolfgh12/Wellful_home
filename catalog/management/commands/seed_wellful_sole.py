from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand

from catalog.models import Category, Product


SHOES = [
    {
        "sku": "WFS-HS-01",
        "slug": "wellful-sole-high-school-slip-on-loafer",
        "name": "Wellful Sole — High School Slip-On Loafer",
        "highlight_badge": "Strictly for High School Students",
        "price_ghs": Decimal("180.00"),  # Placeholder — set real GHS price in Admin
        "stock_quantity": 0,
        "image_filename": "shoe1.jpg",
        "video_filename": "shoe1.mp4",
        "description": (
            "Strictly designed for high school (SHS) students. Built for daily campus wear "
            "and uniform compliance, featuring a lightly pebbled leather-look upper, cushioned "
            "wellful insole, subtle elastic side gusset for easy slip-on comfort, a signature "
            "gold HIGH SCHOOL side tag, and a flexible low-profile rubber sole. Supplied in "
            "assorted student sizes."
        ),
        "specifications": {
            "Audience": "Strictly High School (SHS) Students",
            "Style": "Slip-On School Loafer",
            "Upper Material": "Lightly Pebbled Leather-Look",
            "Closure": "Slip-On with Elastic Side Gusset",
            "Insole": "Cushioned Wellful Footbed",
            "Outsole": "Flexible Low-Profile Rubber",
            "Branding": "Wellful Print & Gold HIGH SCHOOL Side Tag",
        },
    },
    {
        "sku": "WFS-OT-02",
        "slug": "wellful-sole-black-open-toe-slip-on-sandal",
        "name": "Wellful Sole — Black Open-Toe Slip-On Sandal",
        "highlight_badge": "",
        "price_ghs": Decimal("180.00"),  # Placeholder — set real GHS price in Admin
        "stock_quantity": 0,
        "image_filename": "shoe2.jpg",
        "video_filename": "shoe2.mp4",
        "description": (
            "Sleek jet-black open-toe slip-on sandal built for breathable everyday comfort. "
            "Features a satin-sheen lightly pebbled leather-look upper with a vertical center "
            "stitched seam, rounded lower midfoot arch cutout for airflow, zigzag-stitched "
            "elastic ankle collar trim, closed back heel with pull loop, smooth matte black "
            "footbed, and a flat stitched rubber sole with low block heel."
        ),
        "specifications": {
            "Color": "Jet Black",
            "Style": "Open-Toe Closed-Heel Slip-On Sandal",
            "Upper Material": "Lightly Pebbled Leather-Look",
            "Collar Trim": "Zigzag-Stitched Elastic",
            "Ventilation": "Open Toe & Rounded Side Arch Cutout",
            "Outsole": "Flat Stitched Rubber with Low Block Heel",
            "Branding": "Woven Instep Wellful Tab",
        },
    },
    {
        "sku": "WFS-ED-03",
        "slug": "wellful-sole-edition-03",
        "name": "Wellful Sole — Classic Sandal Edition 03",
        "highlight_badge": "",
        "price_ghs": Decimal("180.00"),  # Placeholder — set real GHS price in Admin
        "stock_quantity": 0,
        "image_filename": "shoe3.webp",
        "video_filename": "shoe3.mp4",
        "description": (
            "Durable, comfortable everyday Wellful Sole footwear crafted for reliable daily "
            "wear with cushioned underfoot support and a flexible rubber outsole. Edit this "
            "title and description in Django Admin to match your exact Edition 03 model."
        ),
        "specifications": {
            "Color": "Black",
            "Brand": "Wellful Sole",
            "Outsole": "Flexible Rubber",
            "Supply": "Wholesale Carton & Direct Order",
        },
    },
    {
        "sku": "WFS-ED-04",
        "slug": "wellful-sole-edition-04",
        "name": "Wellful Sole — Classic Sandal Edition 04",
        "highlight_badge": "",
        "price_ghs": Decimal("180.00"),  # Placeholder — set real GHS price in Admin
        "stock_quantity": 0,
        "image_filename": "shoe4.webp",
        "video_filename": "shoe4.mp4",
        "description": (
            "Durable, comfortable everyday Wellful Sole footwear crafted for reliable daily "
            "wear with cushioned underfoot support and a flexible rubber outsole. Edit this "
            "title and description in Django Admin to match your exact Edition 04 model."
        ),
        "specifications": {
            "Color": "Black",
            "Brand": "Wellful Sole",
            "Outsole": "Flexible Rubber",
            "Supply": "Wholesale Carton & Direct Order",
        },
    },
    {
        "sku": "WFS-LD-05",
        "slug": "wellful-sole-ladies-floral-ankle-strap-sandal",
        "name": "Wellful Sole — Ladies Floral Ankle-Strap Sandal",
        "highlight_badge": "Ladies Collection",
        "price_ghs": Decimal("180.00"),  # Placeholder — set real GHS price in Admin
        "stock_quantity": 0,
        "image_filename": "shoe5.webp",
        "video_filename": "shoe5.mp4",
        "description": (
            "Comfortable ladies' everyday black ankle-strap sandal accented with a subtle "
            "floral detail, adjustable gold-tone buckle, contrast-stitched cushioned footbed, "
            "and a contoured low-wedge sole. Finished with a stitched Wellful woven tab on the "
            "outer ankle strap."
        ),
        "specifications": {
            "Audience": "Ladies",
            "Color": "Black",
            "Style": "Floral Ankle-Strap Low-Wedge Sandal",
            "Closure": "Adjustable Gold-Tone Buckle",
            "Footbed": "Contrast-Stitched Cushioned Insole",
            "Outsole": "Contoured Low-Wedge Rubber",
            "Branding": "Woven Wellful Ankle-Strap Tab",
        },
    },
    {
        "sku": "WFS-LD-06",
        "slug": "wellful-sole-ladies-v-cut-ankle-bootie",
        "name": "Wellful Sole — Ladies V-Cut Ankle Bootie",
        "highlight_badge": "Ladies Collection",
        "price_ghs": Decimal("220.00"),  # Placeholder — set real GHS price in Admin
        "stock_quantity": 0,
        "image_filename": "shoe6.webp",
        "video_filename": "shoe6.mp4",
        "description": (
            "Sleek matte-black ladies' slip-on ankle bootie designed with a flattering side "
            "V-cut collar, almond toe profile, contrast stitched welt, and a comfortable low "
            "stacked wood-look block heel. Finished with a neat woven Wellful tag along the "
            "outer collar."
        ),
        "specifications": {
            "Audience": "Ladies",
            "Color": "Matte Black",
            "Style": "Slip-On V-Cut Ankle Bootie",
            "Heel": "Low Stacked Wood-Look Block Heel",
            "Toe Shape": "Almond Toe",
            "Closure": "Slip-On",
            "Branding": "Woven Wellful Collar Tab",
        },
    },
    {
        "sku": "WFS-LD-07",
        "slug": "wellful-sole-ladies-elastic-strap-sandal",
        "name": "Wellful Sole — Ladies Elastic-Strap White-Sole Sandal",
        "highlight_badge": "Ladies Collection",
        "price_ghs": Decimal("160.00"),  # Placeholder — set real GHS price in Admin
        "stock_quantity": 0,
        "image_filename": "shoe7.webp",
        "video_filename": "shoe7.mp4",
        "description": (
            "Lightweight, breathable ladies' slip-on sandal built with wide, stretch-knit black "
            "elastic straps that hug the foot comfortably, paired with a cushioned black footbed "
            "and a sporty sculpted white sole. Finished with a stitched Wellful woven tab on the "
            "upper strap."
        ),
        "specifications": {
            "Audience": "Ladies",
            "Color": "Black / White Sole",
            "Style": "Elastic-Strap Comfort Sandal",
            "Upper Material": "Breathable Stretch-Knit Elastic",
            "Footbed": "Cushioned Matte Black",
            "Outsole": "Lightweight Sculpted White Sole",
            "Branding": "Woven Wellful Strap Tab",
        },
    },
    {
        "sku": "WFS-LD-08",
        "slug": "wellful-sole-ladies-elastic-strap-sandal-edition-02",
        "name": "Wellful Sole — Ladies Elastic-Strap Sandal (Edition 02)",
        "highlight_badge": "Ladies Collection",
        "price_ghs": Decimal("160.00"),  # Placeholder — set real GHS price in Admin
        "stock_quantity": 0,
        "image_filename": "shoe8.webp",
        "video_filename": "shoe8.mp4",
        "description": (
            "Lightweight, breathable ladies' slip-on comfort sandal featuring stretch-knit black "
            "elastic straps, a soft black footbed, and a sculpted white wedge outsole for all-day "
            "walking support. Finished with a stitched Wellful woven tab on the outer strap."
        ),
        "specifications": {
            "Audience": "Ladies",
            "Color": "Black / White Sole",
            "Style": "Elastic-Strap Comfort Sandal",
            "Upper Material": "Breathable Stretch-Knit Elastic",
            "Footbed": "Cushioned Matte Black",
            "Outsole": "Lightweight Sculpted White Sole",
            "Branding": "Woven Wellful Strap Tab",
        },
    },
    {
        "sku": "WFS-BLK-09",
        "slug": "wellful-sole-black-edition-09",
        "name": "Wellful Sole — Black Edition 09",
        "highlight_badge": "",
        "price_ghs": Decimal("180.00"),  # Placeholder — set real GHS price in Admin
        "stock_quantity": 0,
        "image_filename": "bbb.jpg",
        "video_filename": "vid2.mp4",
        "description": (
            "Durable everyday black footwear from Wellful Sole with cushioned underfoot "
            "support and multi-angle product showcase video. Update the title, price, and "
            "stock in Django Admin or /portal/."
        ),
        "specifications": {
            "Color": "Black",
            "Brand": "Wellful Sole",
            "Media": "bbb.jpg & vid2.mp4",
            "Supply": "Wholesale Carton & Direct Order",
        },
    },
]


class Command(BaseCommand):
    help = "Create or update the 4 Wellful Sole footwear products with photos and MP4 videos."

    def add_arguments(self, parser):
        parser.add_argument(
            "--update-text",
            action="store_true",
            help="Also overwrite name, badge, description, and specifications on existing shoes.",
        )
        parser.add_argument(
            "--overwrite-media",
            action="store_true",
            help="Re-copy product image from static/images/ and re-assign video path.",
        )

    def _find_static_image(self, filename):
        candidates = [Path(settings.BASE_DIR) / "static" / "images" / filename]
        if getattr(settings, "STATIC_ROOT", None):
            candidates.append(Path(settings.STATIC_ROOT) / "images" / filename)
        for path in candidates:
            if path.is_file():
                return path
        return None

    def handle(self, *args, **options):
        update_text = options["update_text"]
        overwrite_media = options["overwrite_media"]

        category, cat_created = Category.objects.get_or_create(
            pillar_type="FOOTWEAR",
            defaults={
                "name": "Wellful Sole",
                "slug": "wellful-sole",
                "availability_status": Category.AvailabilityStatus.IN_STOCK,
                "description": (
                    "Comfortable, durable everyday, school, and casual footwear supplied "
                    "across Accra, Tema, and nationwide."
                ),
                "icon": "footprints",
            },
        )
        if cat_created:
            self.stdout.write(self.style.SUCCESS(f"Created category: {category.name}"))
        else:
            self.stdout.write(f"Using existing category: {category.name} (slug={category.slug})")

        media_root = Path(settings.MEDIA_ROOT)
        for item in SHOES:
            product, created = Product.objects.get_or_create(
                sku=item["sku"],
                defaults={
                    "category": category,
                    "name": item["name"],
                    "slug": item["slug"],
                    "highlight_badge": item["highlight_badge"],
                    "price_ghs": item["price_ghs"],
                    "stock_quantity": item["stock_quantity"],
                    "description": item["description"],
                    "specifications": item["specifications"],
                    "is_active": True,
                },
            )

            if not created and update_text:
                product.category = category
                product.name = item["name"]
                product.highlight_badge = item["highlight_badge"]
                product.description = item["description"]
                product.specifications = item["specifications"]
                product.save(
                    update_fields=[
                        "category",
                        "name",
                        "highlight_badge",
                        "description",
                        "specifications",
                        "updated_at",
                    ]
                )

            if overwrite_media or not product.image:
                img_path = self._find_static_image(item["image_filename"])
                if img_path:
                    product.image.save(
                        item["image_filename"],
                        ContentFile(img_path.read_bytes()),
                        save=True,
                    )
                else:
                    self.stdout.write(
                        self.style.WARNING(
                            f"  [MISSING IMAGE] static/images/{item['image_filename']} not found for {product.sku}"
                        )
                    )

            rel_video = f"videos/{item['video_filename']}"
            if overwrite_media or not product.video:
                product.video.name = rel_video
                product.save(update_fields=["video", "updated_at"])

            video_disk_path = media_root / "videos" / item["video_filename"]
            if not video_disk_path.is_file():
                self.stdout.write(
                    self.style.WARNING(
                        f"  [MISSING VIDEO] Upload {item['video_filename']} to {video_disk_path}"
                    )
                )

            status = "CREATED" if created else "EXISTS"
            self.stdout.write(self.style.SUCCESS(f"  [{status}] {product.sku} — {product.name} (GHS {product.price_ghs})"))

        self.stdout.write(
            self.style.WARNING(
                "\nDone. Open Django Admin -> Catalog -> Products to set your exact GHS prices and stock quantities."
            )
        )