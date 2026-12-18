
import cv2
from pathlib import Path

dataset_path = Path("dataset")

for folder in ["clean", "defective"]:
    image_folder = dataset_path / folder

    for image_path in image_folder.iterdir():

        if image_path.name.startswith(("gray_", "resized_", "cv_gray_", "threshold_", "edge_")):
            continue

        if image_path.suffix.lower() in [".jpg", ".jpeg", ".png"]:
            image = cv2.imread(str(image_path))

            if image is not None:
                gray_image = cv2.cvtColor(
                    image, cv2.COLOR_BGR2GRAY
                )

                edges = cv2.Canny(gray_image, 100, 200)

                output_path = image_folder / f"edge_{image_path.name}"
                cv2.imwrite(str(output_path), edges)

                print("Image:", image_path.name)
                print("Edge detection completed!")
                print("Saved:", output_path)
                print("-------------------")
