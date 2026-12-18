
from pathlib import Path
import numpy as np

DATASET_DIR = Path("dataset_processed")

for category in ["clean", "defective"]:
    folder = DATASET_DIR / category

    for file in folder.glob("*.npy"):
        data = np.load(file)

        print(f"\nCategory: {category}")
        print("File:", file.name)
        print("Shape:", data.shape)
        print("Minimum:", data.min())
        print("Maximum:", data.max())
        print("Data type:", data.dtype)

print("\nDataset check completed!")
