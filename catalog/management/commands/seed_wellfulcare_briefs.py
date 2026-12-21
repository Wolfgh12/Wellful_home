from decimal import Decimal
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from PIL import Image

from catalog.models import Category, Product


PRODUCTS = [
    {
        "size_key": "m",
        "name": "Wellfulcare Adult Briefs — Medium (M)",
        "slug": "wellfulcare-adult-briefs-m",
        "sku": "WFC-AB-M-10",
        "texture": "wellfulcare-m.jpg",
        # Exact front panel [L1, F_TOP, R0, F_BOT] from A0 render
        "front_box": (0.39278, 0.58474, 0.60681, 0.76974),
        "description": (
            "Wellfulcare Adult Briefs in Medium (M), waist 81–112 cm (32\"–44\"), "
            "10 pieces per pack. Built with a soft, breathable non-woven cover, "
            "360° breathable protection, high-speed blue ADL absorption channel, "
            "standing inner leak guards, wetness indicator, scent-free core, "
            "and adjustable refastenable frontal tapes."
        ),
        "specifications": {
            "Size": "Medium (M)",
            "Waist Size": "81–112 cm (32\"–44\")",
            "Pack Count": "10 PCS",
            "Pack Dimensions": "18 × 22 × 17 cm (6 cm seal)",
            "Protection": "360° Breathable, Standing Inner Leak Guards",
            "Features": "Wetness Indicator, Scent-Free, Refastenable Tapes",
            "Shelf Life": "3 Years",
            "Origin": "Made in China",
        },
        "is_featured": True,
    },
    {
        "size_key": "l",
        "name": "Wellfulcare Adult Briefs — Large (L)",
        "slug": "wellfulcare-adult-briefs-l",
        "sku": "WFC-AB-L-10",
        "texture": "wellfulcare-l.jpg",
        "front_box": (0.36914, 0.58183, 0.63071, 0.79216),
        "description": (
            "Wellfulcare Adult Briefs in Large (L), waist 101–142 cm (40\"–56\"), "
            "10 pieces per pack. Built with a soft, breathable non-woven cover, "
            "360° breathable protection, high-speed blue ADL absorption channel, "
            "standing inner leak guards, wetness indicator, scent-free core, "
            "and adjustable refastenable frontal tapes."
        ),
        "specifications": {
            "Size": "Large (L)",
            "Waist Size": "101–142 cm (40\"–56\")",
            "Pack Count": "10 PCS",
            "Pack Dimensions": "22 × 25 × 16 cm (8 cm seal)",
            "Protection": "360° Breathable, Standing Inner Leak Guards",
            "Features": "Wetness Indicator, Scent-Free, Refastenable Tapes",
            "Shelf Life": "3 Years",
            "Origin": "Made in China",
        },
        "is_featured": False,
    },
    {
        "size_key": "xl",
        "name": "Wellfulcare Adult Briefs — Extra Large (XL)",
        "slug": "wellfulcare-adult-briefs-xl",
        "sku": "WFC-AB-XL-10",
        "texture": "wellfulcare-xl.jpg",
        "front_box": (0.36914, 0.58183, 0.63071, 0.79216),
        "description": (
            "Wellfulcare Adult Briefs in Extra Large (XL), waist 132–172 cm (52\"–68\"), "
            "10 pieces per pack. Built with a soft, breathable non-woven cover, "
            "360° breathable protection, high-speed blue ADL absorption channel, "
            "standing inner leak guards, wetness indicator, scent-free core, "
            "and adjustable refastenable frontal tapes."
        ),
        "specifications": {
            "Size": "Extra Large (XL)",
            "Waist Size": "132–172 cm (52\"–68\")",
            "Pack Count": "10 PCS",
            "Pack Dimensions": "22 × 25 × 16 cm (8 cm seal)",
            "Protection": "360° Breathable, Standing Inner Leak Guards",
            "Features": "Wetness Indicator, Scent-Free, Refastenable Tapes",
            "Shelf Life": "3 Years",
            "Origin": "Made in China",
        },
        "is_featured": False,
    },
]


class Command(BaseCommand):
    help = "Seed Wellfulcare Adult Briefs (M, L, XL) into Wellful Care with cropped front cover images."

    def handle(self, *args, **options):
        base_dir = Path(settings.BASE_DIR)
        tex_dir = base_dir / "static" / "images" / "products" / "3d"

        # 1. Quick preflight check for 3D viewer files
        self.stdout.write("=== 3D Viewer Preflight Check ===")
        checks = [
            ("static/js/pack3d.js", (base_dir / "static" / "js" / "pack3d.js").exists() and (base_dir / "static" / "js" / "pack3d.js").stat().st_size > 100),
            ("catalog/views.py (_get_product_3d_config)", "_get_product_3d_config" in (base_dir / "catalog" / "views.py").read_text(encoding="utf-8")),
            ("templates/catalog/product_detail.html (pack3dViewport)", "pack3dViewport" in (base_dir / "templates" / "catalog" / "product_detail.html").read_text(encoding="utf-8")),
        ]
        for item in PRODUCTS:
            p = tex_dir / item["texture"]
            checks.append((f"static/images/products/3d/{item['texture']}", p.exists() and p.stat().st_size > 1000))

        for label, ok in checks:
            tag = self.style.SUCCESS("[OK]     ") if ok else self.style.ERROR("[MISSING]")
            self.stdout.write(f"  {tag} {label}")

        # 2. Ensure Wellful Care (MEDICAL) category exists
        category, cat_created = Category.objects.get_or_create(
            pillar_type="MEDICAL",
            defaults={
                "name": "Wellful Care",
                "slug": "wellful-care",
                "availability_status": Category.AvailabilityStatus.IN_STOCK,
                "description": "Diagnostic tools, vital monitors, and everyday health and adult care essentials.",
                "icon": "heart-pulse",
            },
        )
        cat_status = "CREATED" if cat_created else "FOUND"
        self.stdout.write(f"\nCategory [{cat_status}]: {category.name} (status: {category.get_availability_status_display()})")
        if category.availability_status == Category.AvailabilityStatus.COMING_SOON:
            self.stdout.write(
                self.style.WARNING(
                    "  [NOTE] Wellful Care is currently set to COMING_SOON, so products are hidden from public visitors. "
                    "Switch it to 'In Stock' in your Admin Dashboard to make them visible."
                )
            )

        # 3. Create each product once (never overwrite edited prices/stock)
        self.stdout.write("\n=== Seeding Products ===")
        for item in PRODUCTS:
            with transaction.atomic():
                existing = (
                    Product.objects.filter(sku=item["sku"]).first()
                    or Product.objects.filter(slug=item["slug"]).first()
                )
                if existing:
                    product = existing
                    status_msg = "EXISTS "
                else:
                    product = Product.objects.create(
                        category=category,
                        name=item["name"],
                        slug=item["slug"],
                        sku=item["sku"],
                        description=item["description"],
                        specifications=item["specifications"],
                        price_ghs=Decimal("0.00"),
                        stock_quantity=0,
                        is_active=True,
                        is_featured=item["is_featured"],
                    )
                    status_msg = "CREATED"

                img_note = "image kept"
                if not product.image:
                    tex_path = tex_dir / item["texture"]
                    if tex_path.exists():
                        with Image.open(tex_path) as im:
                            im = im.convert("RGB")
                            iw, ih = im.size
                            x0, y0, x1, y1 = item["front_box"]
                            ins = 0.0012
                            box = (
                                int((x0 + ins) * iw),
                                int((y0 + ins) * ih),
                                int((x1 - ins) * iw),
                                int((y1 - ins) * ih),
                            )
                            crop = im.crop(box)
                            buf = BytesIO()
                            crop.save(buf, format="JPEG", quality=92, optimize=True)
                            fname = f"wellfulcare-adult-briefs-{item['size_key']}-front.jpg"
                            product.image.save(fname, ContentFile(buf.getvalue()), save=True)
                            img_note = f"front image cropped ({crop.size[0]}x{crop.size[1]}px)"
                    else:
                        img_note = "no texture found (skipped image)"

                self.stdout.write(
                    f"  [{status_msg}] {product.name} | SKU: {product.sku} | "
                    f"Barcode: {product.barcode} | {img_note} | "
                    f"URL: /catalog/product/{product.slug}/"
                )

        self.stdout.write(self.style.SUCCESS("\nDone. Update the real GHS price & stock quantity for each pack in Admin."))
