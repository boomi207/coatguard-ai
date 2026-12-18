
"""Image preprocessing for CoatGuard AI."""

from io import BytesIO

import numpy as np
from PIL import Image, UnidentifiedImageError

def preprocess_image(image_bytes: bytes, image_size: tuple = (224, 224)):
    """
    Prepare an uploaded image for an AI model.

    Steps:
    1. Read image bytes.
    2. Convert image to RGB.
    3. Resize image.
    4. Normalize pixel values between 0 and 1.
    5. Return a NumPy array.
    """

    try:
        # Read uploaded image
        image = Image.open(BytesIO(image_bytes))

        # Convert to RGB
        image = image.convert("RGB")

        # Resize image
        image = image.resize(image_size)

        # Convert image to NumPy array
        image_array = np.array(image, dtype=np.float32)

        # Normalize pixel values (0–255 to 0–1)
        image_array = image_array / 255.0

        return image_array

    except (UnidentifiedImageError, OSError, ValueError) as error:
        raise ValueError("Invalid image. Please upload a valid image.") from error