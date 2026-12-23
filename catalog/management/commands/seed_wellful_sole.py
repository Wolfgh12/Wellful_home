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