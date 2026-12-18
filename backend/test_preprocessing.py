
from pathlib import Path

from backend.preprocessing import preprocess_image

# Get one image from clean dataset
image_path = next(Path("dataset/clean").glob("*"))

# Read image
with open(image_path, "rb") as file:
    image_bytes = file.read()

# Preprocess image
processed_image = preprocess_image(image_bytes)

print("Image preprocessing successful!")
print("Output shape:", processed_image.shape)
print("Minimum pixel value:", processed_image.min())
print("Maximum pixel value:", processed_image.max())
