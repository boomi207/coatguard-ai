from pathlib import Path
import cv2

INPUT_DIR = Path("dataset_prepared")
OUTPUT_DIR = Path("dataset_threshold")

for category in ["clean", "defective"]:
    input_folder = INPUT_DIR / category
    output_folder = OUTPUT_DIR / category
    output_folder.mkdir(parents=True, exist_ok=True)

    for image_path in input_folder.glob("*.png"):
        image = cv2.imread(str(image_path))

        if image is None:
            print("Unable to read:", image_path.name)
            continue

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        _, threshold = cv2.threshold(
            gray, 127, 255, cv2.THRESH_BINARY
        )

        output_path = output_folder / image_path.name
        cv2.imwrite(str(output_path), threshold)

        print("Thresholded:", category, image_path.name)

print("Thresholding completed!")