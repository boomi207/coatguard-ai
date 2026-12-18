
from pathlib import Path
import shutil

DATASET_DIR = Path("dataset")
OUTPUT_DIR = Path("dataset_prepared")

categories = ["clean", "defective"]

for category in categories:
    source_folder = DATASET_DIR / category
    output_folder = OUTPUT_DIR / category

    output_folder.mkdir(parents=True, exist_ok=True)

    for image_path in source_folder.iterdir():
        if not image_path.is_file():
            continue

        # Keep only original candidate images
        if image_path.name.startswith("image"):
            shutil.copy2(
                image_path,
                output_folder / image_path.name
            )

    print(f"{category}: Preparation completed")

print("\nDataset preparation completed!")
