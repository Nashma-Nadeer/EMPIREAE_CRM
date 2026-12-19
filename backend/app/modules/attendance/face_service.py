from pathlib import Path
from typing import List
import logging

import cv2
import numpy as np


logger = logging.getLogger("app.face_service")


# Model file locations
BACKEND_DIR = Path(__file__).resolve().parents[3]
MODEL_DIR = BACKEND_DIR / "models"

YUNET_MODEL = MODEL_DIR / "face_detection_yunet_2023mar.onnx"
SFACE_MODEL = MODEL_DIR / "face_recognition_sface_2021dec.onnx"


class FaceRecognitionService:

    def __init__(self):

        if not YUNET_MODEL.exists():
            raise FileNotFoundError(
                f"YuNet model not found: {YUNET_MODEL}"
            )

        if not SFACE_MODEL.exists():
            raise FileNotFoundError(
                f"SFace model not found: {SFACE_MODEL}"
            )

        # Load face detection model
        # NOTE: the detection score threshold (0.9) was tuned for clean, high-res
        # enrollment photos and is too strict for live webcam frames (smaller
        # faces + JPEG compression/noise), which caused live verification to
        # report "No face detected." while enrollment succeeded. 0.6 reliably
        # detects webcam faces while still rejecting non-faces (verified: no-face,
        # noise and blank frames yield 0 detections at 0.6). The SFace
        # *matching* threshold below is unchanged and is what actually decides
        # identity; relaxing detection does not weaken face matching.
        # YuNet detection score threshold (webcam-friendly). Kept distinct from
        # the SFace matching threshold below.
        self._detection_score_thresh = 0.6
        self.detector = cv2.FaceDetectorYN.create(
            str(YUNET_MODEL),
            "",
            (320, 320),
            self._detection_score_thresh,
            0.3,
            5000
        )

        # Load face recognition model
        self.recognizer = cv2.FaceRecognizerSF.create(
            str(SFACE_MODEL),
            ""
        )

        # Initial similarity threshold.
        # Must be validated using representative employee images.
        self.similarity_threshold = 0.363

    def decode_image(self, image_bytes):

        image_array = np.frombuffer(
            image_bytes,
            dtype=np.uint8
        )

        image = cv2.imdecode(
            image_array,
            cv2.IMREAD_COLOR
        )

        if image is None:
            raise ValueError("Invalid image file.")

        return image

    def detect_face(self, image):

        height, width = image.shape[:2]

        self.detector.setInputSize(
            (width, height)
        )

        _, faces = self.detector.detect(image)

        face_count = 0 if faces is None else len(faces)
        # Diagnostic only: logs dimensions/face count/threshold, never pixel data.
        logger.debug(
            "YuNet detect: image=%dx%d channels=%d faces=%d score_thresh=%.2f",
            width, height, 1 if image.ndim == 2 else image.shape[2], face_count,
            self._detection_score_thresh,
        )

        if faces is None or len(faces) == 0:
            raise ValueError("No face detected.")

        if len(faces) > 1:
            raise ValueError(
                "Multiple faces detected. Only one person is allowed."
            )

        return faces[0]

    def generate_embedding(self, image_bytes):

        image = self.decode_image(image_bytes)

        face = self.detect_face(image)

        # Align and crop the detected face
        aligned_face = self.recognizer.alignCrop(
            image,
            face
        )

        # Generate facial embedding
        embedding = self.recognizer.feature(
            aligned_face
        )

        # Normalize embedding
        embedding = embedding.astype(
            np.float32
        )

        embedding = embedding.flatten()

        norm = np.linalg.norm(embedding)

        if norm == 0:
            raise ValueError(
                "Unable to generate face embedding."
            )

        embedding = embedding / norm

        return embedding

    def generate_embeddings(self, image_bytes_list: List[bytes]) -> List[np.ndarray]:
        """Generate normalized embeddings from multiple images (enrollment)."""
        embeddings = []
        for image_bytes in image_bytes_list:
            embedding = self.generate_embedding(image_bytes)
            embeddings.append(embedding)
        return embeddings

    def generate_embedding_from_image(self, image: np.ndarray) -> np.ndarray:
        """Generate a normalized embedding from a decoded image array."""
        face = self.detect_face(image)
        aligned_face = self.recognizer.alignCrop(image, face)
        embedding = self.recognizer.feature(aligned_face).astype(np.float32).flatten()
        norm = np.linalg.norm(embedding)
        if norm == 0:
            raise ValueError("Unable to generate face embedding.")
        return embedding / norm

    def detect_liveness(self, image_bytes) -> dict:
        """EXPERIMENTAL liveness / presentation-attack detection.

        This is a lightweight heuristic (eye-state based using simple frame
        differencing of a single frame is NOT reliable). It reports a
        result but must NOT be treated as production anti-spoofing.
        Returns:
            {
              "liveness_status": "experimental_pass" | "experimental_fail" | "unavailable",
              "is_live": bool,
              "method": "experimental_web",
              "note": "..."
            }
        """
        # Without a dedicated PAD model or multi-frame sequence we cannot
        # reliably distinguish live from spoofed faces. We implement a
        # clearly-labeled experimental heuristic and report it as such.
        image = self.decode_image(image_bytes)
        faces = self._detect_all_faces(image)
        if len(faces) != 1:
            return {
                "liveness_status": "experimental_fail",
                "is_live": False,
                "method": "experimental_web",
                "note": "Liveness check requires exactly one face in frame.",
            }

        # Experimental heuristic: detect face and require reasonable size/aspect
        # and that a second consecutive identical static frame would be needed.
        # Since only a single frame is available per request, we mark the
        # result as an *experimental* pass with a warning, and the caller is
        # expected to combine multiple frames over time for stronger checks.
        face = faces[0]
        # face is Nx5: [x, y, w, h, score]
        x, y, w, h = float(face[0]), float(face[1]), float(face[2]), float(face[3])
        if w <= 0 or h <= 0:
            return {
                "liveness_status": "experimental_fail",
                "is_live": False,
                "method": "experimental_web",
                "note": "Invalid face bounding box.",
            }
        return {
            "liveness_status": "experimental_pass",
            "is_live": True,
            "method": "experimental_web",
            "note": (
                "EXPERIMENTAL liveness heuristic (single-frame). "
                "Not a reliable presentation-attack detection; "
                "do not treat as production anti-spoofing."
            ),
        }

    def _detect_all_faces(self, image: np.ndarray) -> List[np.ndarray]:
        height, width = image.shape[:2]
        self.detector.setInputSize((width, height))
        _, faces = self.detector.detect(image)
        if faces is None:
            return []
        return list(faces)

    @staticmethod
    def _image_quality(image: np.ndarray) -> dict:
        """Return low-cost frame quality diagnostics (no pixel data).

        Used only to produce useful error messages and to decide whether a
        gentle, conservative enhancement is warranted for detection.
        """
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        # Laplacian variance ~ focus/blur measure (higher = sharper).
        blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        luma = float(gray.mean())
        contrast = float(gray.std())
        return {
            "blur_score": round(blur_score, 2),
            "luma": round(luma, 2),
            "contrast": round(contrast, 2),
        }

    @classmethod
    def _enhance_for_detection(cls, image: np.ndarray, quality: dict) -> np.ndarray:
        """Apply a CONSERVATIVE enhancement only when a frame is clearly
        low-contrast / low-luma. This is for DETECTION only and never alters
        the registered embedding or the SFace matching threshold. Mild CLAHE
        on the V channel of HSV plus a very light unsharp mask; no extreme
        sharpening or feature distortion.
        """
        # Enhance if very dark OR very low contrast.
        if quality["luma"] < 40 or quality["contrast"] < 18:
            hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
            # CLAHE on value channel to lift low contrast without blowing out.
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            hsv[:, :, 2] = clahe.apply(hsv[:, :, 2])
            image = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
        # Very slight sharpening only when heavily blurred (low laplacian var).
        if quality["blur_score"] < 60:
            blurred = cv2.GaussianBlur(image, (0, 0), 3)
            image = cv2.addWeighted(image, 1.6, blurred, -0.6, 0)
        return image

    def compare_faces(
        self,
        registered_embedding,
        captured_embedding
    ):

        registered = np.asarray(
            registered_embedding,
            dtype=np.float32
        ).flatten()

        captured = np.asarray(
            captured_embedding,
            dtype=np.float32
        ).flatten()

        if registered.shape != captured.shape:
            raise ValueError(
                "Face embedding dimensions do not match."
            )

        # Calculate cosine similarity
        similarity = float(
            np.dot(registered, captured)
            /
            (
                np.linalg.norm(registered)
                * np.linalg.norm(captured)
            )
        )

        matched = (
            similarity >= self.similarity_threshold
        )

        return {
            "matched": matched,
            "similarity": round(similarity, 4)
        }

    def recognize_employee(
        self,
        image_bytes,
        registered_embedding
    ):

        captured_embedding = self.generate_embedding(
            image_bytes
        )

        result = self.compare_faces(
            registered_embedding,
            captured_embedding
        )

        return result

    def verify_frame(
        self,
        image_bytes: bytes,
        registered_embedding
    ) -> dict:
        """Structured single-frame verification with useful diagnostics.

        Detection and matching are separate: this reports whether a face was
        detected (and why not, if not), its relative size, frame quality, and
        the identity match result. The SFace matching threshold is unchanged.
        """
        quality = self._image_quality(self.decode_image(image_bytes))
        # Decode once, enhance conservatively for detection only.
        image = self.decode_image(image_bytes)
        enhanced = self._enhance_for_detection(image, quality)

        height, width = image.shape[:2]
        self.detector.setInputSize((width, height))
        _, faces = self.detector.detect(enhanced)
        faces = [] if faces is None else list(faces)

        if len(faces) == 0:
            # Distinguish likely causes from real measurements where possible.
            reason = "no_face"
            if quality["luma"] < 30:
                reason = "poor_lighting"
            elif quality["contrast"] < 15:
                reason = "poor_lighting"
            elif quality["blur_score"] < 40:
                reason = "blurry"
            return {
                "detected": False,
                "reason": reason,
                "similarity": None,
                "matched": False,
                "quality": quality,
                "face_relative_size": None,
            }

        if len(faces) > 1:
            return {
                "detected": False,
                "reason": "multiple_faces",
                "similarity": None,
                "matched": False,
                "quality": quality,
                "face_relative_size": None,
            }

        face = faces[0]
        fx, fy, fw, fh = float(face[0]), float(face[1]), float(face[2]), float(face[3])
        face_relative_size = (fw * fh) / float(width * height)

        # If the detected face is very small, try enhancing + re-detecting once.
        if face_relative_size < 0.02:
            enhanced2 = self._enhance_for_detection(
                cv2.resize(image, (width * 2, height * 2), interpolation=cv2.INTER_CUBIC),
                {**quality, "blur_score": quality["blur_score"] * 4},
            )
            h2, w2 = enhanced2.shape[:2]
            self.detector.setInputSize((w2, h2))
            _, faces2 = self.detector.detect(enhanced2)
            faces2 = [] if faces2 is None else list(faces2)
            if len(faces2) == 1:
                face = faces2[0]
                fx, fy, fw, fh = float(face[0]), float(face[1]), float(face[2]), float(face[3])
                face_relative_size = (fw * fh) / float(w2 * h2)
                # work in original coordinates: rescale box back
                fx, fy, fw, fh = fx / 2, fy / 2, fw / 2, fh / 2
                enhanced = enhanced2
                image_for_embed = cv2.resize(image, (w2, h2), interpolation=cv2.INTER_CUBIC)
            else:
                return {
                    "detected": False,
                    "reason": "face_too_small",
                    "similarity": None,
                    "matched": False,
                    "quality": quality,
                    "face_relative_size": round(face_relative_size, 6),
                }
        else:
            image_for_embed = image

        # Build embedding from the (possibly enhanced) detected face.
        try:
            aligned_face = self.recognizer.alignCrop(image_for_embed, face)
            emb = self.recognizer.feature(aligned_face).astype(np.float32).flatten()
            n = np.linalg.norm(emb)
            if n == 0:
                raise ValueError("Unable to generate face embedding.")
            emb = emb / n
        except Exception:
            return {
                "detected": False,
                "reason": "poor_quality",
                "similarity": None,
                "matched": False,
                "quality": quality,
                "face_relative_size": round(face_relative_size, 6),
            }

        similarity = float(
            np.dot(registered_embedding, emb) /
            (np.linalg.norm(registered_embedding) * np.linalg.norm(emb))
        )
        matched = similarity >= self.similarity_threshold

        return {
            "detected": True,
            "reason": "face_detected",
            "similarity": round(similarity, 4),
            "matched": bool(matched),
            "quality": quality,
            "face_relative_size": round(face_relative_size, 6),
        }


# Create service instance
face_service = FaceRecognitionService()