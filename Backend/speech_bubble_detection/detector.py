import os
import cv2
import numpy as np
from ultralytics import YOLO


class SpeechBubbleDetector:
    def __init__(self, model_path: str):
        """
        Initializes the YOLOv8 instance segmentation model.
        """
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Model weights not found at: {model_path}")

        print(f"Initializing Production Speech Bubble Detector from {model_path}...")
        self.model = YOLO(model_path)

    def process_page(
        self,
        image_path: str,
        conf: float = 0.2,
        imgsz: int = 1024,
        border_erosion: int = 2,
    ):
        """
        Runs bubble segmentation on a manga page and extracts structured mask tensors.

        Args:
            image_path: Absolute string path to the raw input page layout.
            conf: Prediction threshold (0.2 recommended to capture jagged action bubbles).
            imgsz: Network downscale training resolution.

        Returns:
            dict: Structured data dictionary containing:
                - "combined_mask": A flat 2D numpy array layout for global context inpainting.
                - "bubbles": A list of dicts for each bubble containing its 'id', 'bbox', 'mask', and 'area'.
                - "annotated_img": Debugging preview canvas.
        """
        image = cv2.imread(image_path)
        if image is None:
            raise FileNotFoundError(
                f"Could not read asset profile path at: {image_path}"
            )

        h, w = image.shape[:2]

        results = self.model.predict(
            source=image, imgsz=imgsz, conf=conf, verbose=False
        )[0]

        combined_mask = np.zeros((h, w), dtype=np.uint8)
        bubble_list = []
        bubble_boxes = []

        if results.masks is not None:
            for i, (mask, box) in enumerate(zip(results.masks.data, results.boxes)):

                mask_np = mask.cpu().numpy()
                mask_resized = cv2.resize(
                    mask_np, (w, h), interpolation=cv2.INTER_LINEAR
                )

                binary_mask = (mask_resized > 0.1).astype(np.uint8) * 255

                kernel = np.ones((5, 5), np.uint8)
                binary_mask = cv2.morphologyEx(binary_mask, cv2.MORPH_CLOSE, kernel)

                binary_mask = cv2.dilate(binary_mask, kernel, iterations=1)
                binary_mask = cv2.erode(binary_mask, kernel, iterations=border_erosion)

                contours, _ = cv2.findContours(
                    binary_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
                )
                points = []
                if contours:
                    largest_contour = max(contours, key=cv2.contourArea)

                    epsilon = 0.005 * cv2.arcLength(largest_contour, True)
                    approx_polygon = cv2.approxPolyDP(largest_contour, epsilon, True)

                    points = [
                        {"x": float(pt[0][0]), "y": float(pt[0][1])}
                        for pt in approx_polygon
                    ]
                # ------------------------------------------------------------

                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                bubble_boxes.append((x1, y1, x2, y2))

                combined_mask = cv2.bitwise_or(combined_mask, binary_mask)

                bubble_list.append(
                    {
                        "bubble_id": i + 1,
                        "bbox": {
                            "x1": int(x1),
                            "y1": int(y1),
                            "x2": int(x2),
                            "y2": int(y2),
                        },
                        "points": points,
                        "mask": binary_mask,
                        "area_px": int(np.sum(binary_mask > 0)),
                    }
                )

        annotated_image = image.copy()
        overlay = image.copy()
        overlay[combined_mask > 0] = [
            0,
            120,
            255,
        ]
        annotated_image = cv2.addWeighted(overlay, 0.4, annotated_image, 0.6, 0)

        for i, (x1, y1, x2, y2) in enumerate(bubble_boxes):
            cv2.rectangle(annotated_image, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(
                annotated_image,
                f"bubble_{i}",
                (x1, y1 - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 255, 0),
                1,
            )

        return {
            "combined_mask": combined_mask,
            "bubbles": bubble_list,
            "annotated_img": annotated_image,
        }
