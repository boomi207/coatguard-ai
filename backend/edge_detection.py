from pathlib import Path
import cv2

INPUT_DIR = Path("dataset_prepared")
OUTPUT_DIR = Path("dataset_edges")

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
        edges = cv2.Canny(gray, 100, 200)

        output_path = output_folder / image_path.name
        cv2.imwrite(str(output_path), edges)

        print("Edge detected:", category, image_path.name)

print("Edge Detection completed!")