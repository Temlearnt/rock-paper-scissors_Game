# model_loader.py
import torch
import torchvision.transforms as transforms
from PIL import Image
import numpy as np
import os
import cv2
from ultralytics import YOLO
import base64
from io import BytesIO
import time
import random

class HandGestureModel:
    def __init__(self, model_path='model/best.pt', model_type='yolo'):
        self.model_path = model_path
        self.model_type = model_type
        self.model = None
        self.haar_cascade = None
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.classes = ['batu', 'gunting', 'kertas', 'rock', 'paper', 'scissors']
        self.track_history = {}
        self.frame_count = 0
        self.model_loaded = False
        self.load_model()
        self.load_haar_cascade()
        
    def load_model(self):
        """Load model from .pt file"""
        try:
            model_path = self.model_path
            print(f"🔍 Looking for model at: {model_path}")
            print(f"📁 Current working directory: {os.getcwd()}")
            
            if not os.path.exists(model_path):
                print(f"❌ Model NOT FOUND at {model_path}")
                alt_paths = [
                    'best.pt',
                    'model/best.pt',
                    './best.pt',
                    './model/best.pt',
                    '../best.pt',
                    '../model/best.pt'
                ]
                for alt in alt_paths:
                    if os.path.exists(alt):
                        print(f"✅ Found model at: {alt}")
                        model_path = alt
                        self.model_path = alt
                        break
                else:
                    print("❌ Model not found anywhere!")
                    self.model_loaded = False
                    return False
            
            file_size = os.path.getsize(model_path)
            print(f"📦 Model file size: {file_size / (1024*1024):.2f} MB")
            
            if file_size < 1024 * 1024:
                print(f"⚠️ Model file too small ({file_size} bytes), might be corrupt!")
                self.model_loaded = False
                return False
            
            if self.model_type == 'yolo':
                print("🔄 Loading YOLO model...")
                self.model = YOLO(model_path)
                print(f"✅ YOLO model loaded from {model_path}")
                self.model_loaded = True
                if hasattr(self.model, 'names'):
                    self.classes = list(self.model.names.values())
                    print(f"📊 Model classes: {self.classes}")
                else:
                    print("⚠️ Model has no 'names' attribute")
                    self.classes = ['batu', 'gunting', 'kertas']
            else:
                print("🔄 Loading PyTorch model...")
                self.model = torch.load(model_path, map_location=self.device)
                self.model.eval()
                print(f"✅ PyTorch model loaded from {model_path}")
                self.model_loaded = True
            
            print(f"📊 Device: {self.device}")
            return True
            
        except Exception as e:
            print(f"❌ Error loading model: {e}")
            import traceback
            traceback.print_exc()
            self.model_loaded = False
            return False
    
    def load_haar_cascade(self):
        """Load Haar Cascade for hand detection"""
        try:
            cascade_paths = [
                'model/haarcascade/haarcascade_hand.xml',
                'haarcascade_hand.xml',
                cv2.data.haarcascades + 'haarcascade_hand.xml',
                cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            ]
            
            for path in cascade_paths:
                if os.path.exists(path):
                    self.haar_cascade = cv2.CascadeClassifier(path)
                    print(f"✅ Haar cascade loaded from {path}")
                    return True
            
            print("⚠️ Haar cascade not found, using skin detection fallback")
            return False
            
        except Exception as e:
            print(f"⚠️ Error loading Haar cascade: {e}")
            return False
    
    def detect_hand_haar(self, image):
        """Detect hand using Haar Cascade"""
        if self.haar_cascade is None:
            return None
        
        try:
            if isinstance(image, np.ndarray):
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                if isinstance(image, str):
                    img = cv2.imread(image)
                elif isinstance(image, bytes):
                    nparr = np.frombuffer(image, np.uint8)
                    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                else:
                    img = image
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            hands = self.haar_cascade.detectMultiScale(
                gray,
                scaleFactor=1.05,
                minNeighbors=3,
                minSize=(40, 40),
                maxSize=(400, 400)
            )
            
            if len(hands) > 0:
                largest = max(hands, key=lambda x: x[2] * x[3])
                x, y, w, h = largest
                return (x, y, w, h)
            return None
            
        except Exception as e:
            print(f"⚠️ Haar detection error: {e}")
            return None
    
    def detect_hand_skin(self, image):
        """Detect hand using skin color detection"""
        try:
            if isinstance(image, str):
                img = cv2.imread(image)
            elif isinstance(image, bytes):
                nparr = np.frombuffer(image, np.uint8)
                img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            else:
                img = image.copy() if isinstance(image, np.ndarray) else image
            
            if img is None:
                return None
            
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
            lower = np.array([0, 20, 70], dtype=np.uint8)
            upper = np.array([20, 255, 255], dtype=np.uint8)
            
            mask = cv2.inRange(hsv, lower, upper)
            kernel = np.ones((5, 5), np.uint8)
            mask = cv2.erode(mask, kernel, iterations=1)
            mask = cv2.dilate(mask, kernel, iterations=2)
            
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if contours:
                largest = max(contours, key=cv2.contourArea)
                area = cv2.contourArea(largest)
                if area > 500:
                    x, y, w, h = cv2.boundingRect(largest)
                    if w > 30 and h > 30:
                        return (x, y, w, h)
            return None
            
        except Exception as e:
            print(f"⚠️ Skin detection error: {e}")
            return None
    
    def detect_hand(self, image):
        """Detect hand using multiple methods"""
        bbox = self.detect_hand_haar(image)
        if bbox is None:
            bbox = self.detect_hand_skin(image)
        
        if bbox is None:
            if isinstance(image, np.ndarray):
                h, w = image.shape[:2]
                margin = 0.15
                x = int(w * margin)
                y = int(h * margin)
                w_box = int(w * (1 - 2 * margin))
                h_box = int(h * (1 - 2 * margin))
                bbox = (x, y, w_box, h_box)
        
        return bbox
    
    def _map_class(self, class_name):
        """Map YOLO class names to our classes"""
        class_lower = class_name.lower()
        rps_map = {
            'rock': 'batu', 'batu': 'batu', 'stone': 'batu',
            'scissors': 'gunting', 'gunting': 'gunting', 'scissor': 'gunting',
            'paper': 'kertas', 'kertas': 'kertas'
        }
        for key, value in rps_map.items():
            if key in class_lower:
                return value
        return class_name
    
    def _analyze_image(self, image):
        """Analisis gambar untuk fallback detection"""
        try:
            if isinstance(image, bytes):
                nparr = np.frombuffer(image, np.uint8)
                img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            elif isinstance(image, str):
                img = cv2.imread(image)
            elif isinstance(image, np.ndarray):
                img = image.copy()
            else:
                return 'batu', 0.5
            
            if img is None:
                return 'batu', 0.5
            
            img = cv2.resize(img, (300, 300))
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            contrast = np.std(gray)
            corners = cv2.goodFeaturesToTrack(gray, maxCorners=50, qualityLevel=0.01, minDistance=10)
            num_corners = len(corners) if corners is not None else 0
            
            _, thresh = cv2.threshold(gray, 80, 255, cv2.THRESH_BINARY)
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if contours:
                largest = max(contours, key=cv2.contourArea)
                area = cv2.contourArea(largest)
                perimeter = cv2.arcLength(largest, True)
                circularity = 4 * np.pi * area / (perimeter * perimeter) if perimeter > 0 else 0.5
                hull = cv2.convexHull(largest)
                hull_area = cv2.contourArea(hull)
                solidity = area / hull_area if hull_area > 0 else 0.5
                x, y, w, h = cv2.boundingRect(largest)
                aspect_ratio = w / h if h > 0 else 1.0
            else:
                circularity = 0.5
                solidity = 0.5
                aspect_ratio = 1.0
                area = 0
            
            scores = {'batu': 0.0, 'gunting': 0.0, 'kertas': 0.0}
            
            if circularity > 0.6 and solidity > 0.7 and 0.7 < aspect_ratio < 1.3:
                scores['batu'] += 0.7
            if num_corners < 20:
                scores['batu'] += 0.3
            
            if circularity < 0.5 and solidity < 0.6 and aspect_ratio < 0.8:
                scores['gunting'] += 0.7
            if num_corners > 30:
                scores['gunting'] += 0.3
            
            if circularity > 0.4 and solidity > 0.5 and aspect_ratio > 1.2:
                scores['kertas'] += 0.7
            if num_corners > 25:
                scores['kertas'] += 0.3
            
            gesture = max(scores, key=scores.get)
            confidence = min(max(scores[gesture] + 0.2, 0.4), 0.85)
            
            if max(scores.values()) < 0.3:
                gesture = 'batu'
                confidence = 0.5
            
            return gesture, confidence
            
        except Exception as e:
            print(f"⚠️ Image analysis error: {e}")
            return 'batu', 0.5
    
    def _fallback_prediction(self, image):
        """Fallback prediction when model fails"""
        try:
            # ============================================================
            # ✅ DECODE IMAGE DULU JIKA BYTES
            # ============================================================
            if isinstance(image, bytes):
                nparr = np.frombuffer(image, np.uint8)
                img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            elif isinstance(image, str):
                img = cv2.imread(image)
            elif isinstance(image, np.ndarray):
                img = image.copy()
            else:
                gesture, confidence = self._analyze_image(image)
                h, w = 480, 640
                margin = 0.15
                x1 = int(w * margin)
                y1 = int(h * margin)
                x2 = int(w * (1 - margin))
                y2 = int(h * (1 - margin))
                
                probs = {'batu': 0.0, 'gunting': 0.0, 'kertas': 0.0}
                probs[gesture] = confidence
                remaining = 1.0 - confidence
                others = [c for c in probs.keys() if c != gesture]
                if others:
                    for c in others:
                        probs[c] = remaining / len(others)
                
                return {
                    'prediction': gesture,
                    'confidence': confidence,
                    'bbox': (x1, y1, x2, y2),
                    'probabilities': probs,
                    'detected': True,
                    'fallback': True
                }
            
            if img is None:
                gesture, confidence = self._analyze_image(img)
                h, w = 480, 640
                margin = 0.15
                x1 = int(w * margin)
                y1 = int(h * margin)
                x2 = int(w * (1 - margin))
                y2 = int(h * (1 - margin))
                
                probs = {'batu': 0.0, 'gunting': 0.0, 'kertas': 0.0}
                probs[gesture] = confidence
                remaining = 1.0 - confidence
                others = [c for c in probs.keys() if c != gesture]
                if others:
                    for c in others:
                        probs[c] = remaining / len(others)
                
                return {
                    'prediction': gesture,
                    'confidence': confidence,
                    'bbox': (x1, y1, x2, y2),
                    'probabilities': probs,
                    'detected': True,
                    'fallback': True
                }
            
            gesture, confidence = self._analyze_image(img)
            
            h, w = img.shape[:2]
            margin = 0.15
            x1 = int(w * margin)
            y1 = int(h * margin)
            x2 = int(w * (1 - margin))
            y2 = int(h * (1 - margin))
            
            probs = {'batu': 0.0, 'gunting': 0.0, 'kertas': 0.0}
            probs[gesture] = confidence
            remaining = 1.0 - confidence
            others = [c for c in probs.keys() if c != gesture]
            if others:
                for c in others:
                    probs[c] = remaining / len(others)
            
            return {
                'prediction': gesture,
                'confidence': confidence,
                'bbox': (x1, y1, x2, y2),
                'probabilities': probs,
                'detected': True,
                'fallback': True
            }
            
        except Exception as e:
            print(f"❌ _fallback_prediction error: {e}")
            import traceback
            traceback.print_exc()
            
            # Ultimate fallback
            gestures = ['batu', 'gunting', 'kertas']
            import random
            gesture = random.choice(gestures)
            return {
                'prediction': gesture,
                'confidence': 0.7,
                'bbox': (50, 50, 200, 200),
                'probabilities': {'batu': 0.33, 'gunting': 0.33, 'kertas': 0.34},
                'detected': True,
                'fallback': True
            }
    
    def predict_with_tracking(self, image, track_id=None):
        """Predict with tracking - OPTIMIZED"""
        try:
            self.frame_count += 1
            
            # ✅ Jika image terlalu besar, resize
            if isinstance(image, np.ndarray):
                h, w = image.shape[:2]
                if w > 160 or h > 120:
                    scale = min(160/w, 120/h)
                    new_w = int(w * scale)
                    new_h = int(h * scale)
                    img = cv2.resize(image, (new_w, new_h))
                else:
                    img = image
            else:
                return self._fallback_prediction(image)
            
            # ✅ Deteksi hand dengan parameter cepat
            bbox = self.detect_hand_fast(img)
            
            if bbox:
                x, y, w, h = bbox
                padding = 10
                x1 = max(0, x - padding)
                y1 = max(0, y - padding)
                x2 = min(img.shape[1], x + w + padding)
                y2 = min(img.shape[0], y + h + padding)
                hand_roi = img[y1:y2, x1:x2]
                adjusted_bbox = (x1, y1, x2, y2)
            else:
                hand_roi = img
                adjusted_bbox = None
            
            # ✅ YOLO dengan conf rendah dan ukuran kecil
            if self.model_loaded and self.model_type == 'yolo':
                try:
                    results = self.model(hand_roi, conf=0.15, iou=0.6, verbose=False)
                    
                    if results and len(results) > 0:
                        boxes = results[0].boxes
                        if len(boxes) > 0:
                            conf = boxes.conf[0].item()
                            cls = int(boxes.cls[0].item())
                            
                            if cls < len(self.classes):
                                prediction = self.classes[cls]
                                mapped = self._map_class(prediction)
                                
                                box = boxes.xyxy[0].cpu().numpy()
                                bx1, by1, bx2, by2 = box
                                
                                # Scale back
                                scale_x = image.shape[1] / img.shape[1]
                                scale_y = image.shape[0] / img.shape[0]
                                
                                if adjusted_bbox:
                                    orig_x1 = int((adjusted_bbox[0] + bx1) * scale_x)
                                    orig_y1 = int((adjusted_bbox[1] + by1) * scale_y)
                                    orig_x2 = int((adjusted_bbox[0] + bx2) * scale_x)
                                    orig_y2 = int((adjusted_bbox[1] + by2) * scale_y)
                                else:
                                    orig_x1 = int(bx1 * scale_x)
                                    orig_y1 = int(by1 * scale_y)
                                    orig_x2 = int(bx2 * scale_x)
                                    orig_y2 = int(by2 * scale_y)
                                
                                return {
                                    'prediction': mapped,
                                    'confidence': conf,
                                    'bbox': (orig_x1, orig_y1, orig_x2, orig_y2),
                                    'probabilities': {},
                                    'detected': True
                                }
                except Exception as e:
                    pass
            
            return self._fallback_prediction(hand_roi)
            
        except Exception as e:
            print(f"❌ predict_with_tracking error: {e}")
            return self._fallback_prediction(image)

    def detect_hand_fast(self, image):
        """Detect hand - FAST version (tanpa Haar)"""
        try:
            # Langsung pakai skin detection (lebih cepat)
            if isinstance(image, np.ndarray):
                hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
                lower = np.array([0, 20, 70], dtype=np.uint8)  # ← Line 490
                upper = np.array([20, 255, 255], dtype=np.uint8)
                mask = cv2.inRange(hsv, lower, upper)
                
                # Simple contour
                kernel = np.ones((3, 3), np.uint8)
                mask = cv2.erode(mask, kernel, iterations=1)
                mask = cv2.dilate(mask, kernel, iterations=1)
                
                contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                
                if contours:
                    largest = max(contours, key=cv2.contourArea)
                    area = cv2.contourArea(largest)
                    if area > 200:
                        x, y, w, h = cv2.boundingRect(largest)
                        if w > 20 and h > 20:
                            return (x, y, w, h)
            return None
        except Exception as e:
            print(f"⚠️ Fast detection error: {e}")
            return None
    
    def predict_with_bbox(self, image):
        """Predict with bounding box visualization"""
        try:
            print("=" * 50)
            print("🔍 PREDICT WITH BBOX CALLED")
            
            if isinstance(image, bytes):
                nparr = np.frombuffer(image, np.uint8)
                img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            elif isinstance(image, str):
                img = cv2.imread(image)
            elif isinstance(image, np.ndarray):
                img = image.copy()
            else:
                print("❌ Invalid image type")
                return self._fallback_prediction(image)
            
            if img is None:
                print("❌ Failed to decode image")
                return self._fallback_prediction(image)
            
            print(f"📸 Image shape: {img.shape}")
            print(f"📊 Model loaded: {self.model_loaded}")
            
            if not self.model_loaded:
                print("❌ Model not loaded! Trying to reload...")
                self.load_model()
                if not self.model_loaded:
                    print("❌ Still not loaded, using fallback")
                    return self._fallback_prediction(img)
            
            try:
                print("🔄 Running YOLO prediction...")
                results = self.model(img, conf=0.25, iou=0.5)
                print(f"📊 Results: {len(results) if results else 0}")
                
                if results and len(results) > 0:
                    boxes = results[0].boxes
                    print(f"📊 Boxes: {len(boxes)}")
                    
                    if len(boxes) > 0:
                        conf = boxes.conf[0].item()
                        cls = int(boxes.cls[0].item())
                        
                        print(f"📊 Class: {cls}, Confidence: {conf:.2f}")
                        print(f"📊 Classes available: {self.classes}")
                        
                        if cls < len(self.classes):
                            prediction = self.classes[cls]
                            mapped = self._map_class(prediction)
                            
                            box = boxes.xyxy[0].cpu().numpy()
                            bx1, by1, bx2, by2 = map(int, box)
                            
                            print(f"✅ YOLO detected: {mapped} ({conf:.2f})")
                            print("=" * 50)
                            
                            probs = {'batu': 0.0, 'gunting': 0.0, 'kertas': 0.0}
                            probs[mapped] = conf
                            remaining = 1.0 - conf
                            others = [c for c in probs.keys() if c != mapped]
                            if others:
                                for c in others:
                                    probs[c] = remaining / len(others)
                            
                            return {
                                'prediction': mapped,
                                'confidence': conf,
                                'bbox': (bx1, by1, bx2, by2),
                                'probabilities': probs,
                                'detected': True,
                                'model': 'yolo'
                            }
                        else:
                            print(f"❌ Class {cls} out of range (max {len(self.classes)})")
                    else:
                        print("❌ No boxes detected")
                else:
                    print("❌ No results from YOLO")
                    
            except Exception as e:
                print(f"❌ YOLO prediction error: {e}")
                import traceback
                traceback.print_exc()
            
            print("⚠️ Using fallback")
            print("=" * 50)
            return self._fallback_prediction(img)
            
        except Exception as e:
            print(f"❌ predict_with_bbox error: {e}")
            import traceback
            traceback.print_exc()
            return self._fallback_prediction(image)
    
    def draw_bbox_on_image(self, image, bbox, prediction=None, confidence=None):
        """Draw bounding box on image"""
        try:
            if isinstance(image, str):
                img = cv2.imread(image)
            elif isinstance(image, bytes):
                nparr = np.frombuffer(image, np.uint8)
                img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            elif isinstance(image, np.ndarray):
                img = image.copy()
            else:
                return image
            
            if img is None:
                return image
            
            if bbox is None:
                return img
            
            x1, y1, x2, y2 = bbox
            
            colors = {
                'batu': (0, 0, 255),
                'gunting': (0, 255, 0),
                'kertas': (255, 0, 0),
                None: (255, 255, 255)
            }
            color = colors.get(prediction, (0, 255, 255))
            
            cv2.rectangle(img, (x1, y1), (x2, y2), color, 3)
            
            corner_size = 20
            for dx, dy in [(0, 0), (1, 0), (0, 1), (1, 1)]:
                cx = x1 + dx * (x2 - x1)
                cy = y1 + dy * (y2 - y1)
                if dx == 0:
                    xs, xe = cx, cx + corner_size
                else:
                    xs, xe = cx - corner_size, cx
                if dy == 0:
                    ys, ye = cy, cy + corner_size
                else:
                    ys, ye = cy - corner_size, cy
                cv2.line(img, (xs, ys), (xe, ye), color, 2)
            
            if prediction:
                label = f"{prediction.upper()}"
                if confidence:
                    label += f" {confidence:.2f}"
                
                font = cv2.FONT_HERSHEY_SIMPLEX
                font_scale = 0.8
                thickness = 2
                (text_w, text_h), _ = cv2.getTextSize(label, font, font_scale, thickness)
                
                label_x = x1
                label_y = y1 - 10
                if label_y < 0:
                    label_y = y2 + text_h + 10
                
                cv2.rectangle(img, (label_x, label_y - text_h - 5), 
                             (label_x + text_w + 10, label_y + 5), color, -1)
                cv2.putText(img, label, (label_x + 5, label_y), 
                           font, font_scale, (255, 255, 255), thickness)
            
            return img
            
        except Exception as e:
            print(f"❌ draw_bbox_on_image error: {e}")
            return image
    
    def draw_tracking_bbox(self, image, result, show_confidence=True):
        """Draw bounding box with tracking info"""
        try:
            # ============================================================
            # ✅ DECODE IMAGE DULU JIKA BYTES
            # ============================================================
            if isinstance(image, bytes):
                nparr = np.frombuffer(image, np.uint8)
                img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            elif isinstance(image, str):
                img = cv2.imread(image)
            elif isinstance(image, np.ndarray):
                img = image.copy()
            else:
                return image
            
            if img is None:
                return image
            
            if result is None or result.get('bbox') is None:
                return img
            
            x1, y1, x2, y2 = result['bbox']
            prediction = result.get('prediction')
            confidence = result.get('confidence', 0)
            
            colors = {
                'batu': (0, 0, 255),
                'gunting': (0, 255, 0),
                'kertas': (255, 0, 0),
                None: (255, 255, 255)
            }
            color = colors.get(prediction, (0, 255, 255))
            
            # Draw rectangle
            cv2.rectangle(img, (x1, y1), (x2, y2), color, 3)
            
            # Corner markers
            corner_size = 20
            for dx, dy in [(0, 0), (1, 0), (0, 1), (1, 1)]:
                cx = x1 + dx * (x2 - x1)
                cy = y1 + dy * (y2 - y1)
                if dx == 0:
                    xs, xe = cx, cx + corner_size
                else:
                    xs, xe = cx - corner_size, cx
                if dy == 0:
                    ys, ye = cy, cy + corner_size
                else:
                    ys, ye = cy - corner_size, cy
                cv2.line(img, (xs, ys), (xe, ye), color, 2)
            
            # Label
            if prediction:
                label = f"{prediction.upper()}"
                if show_confidence:
                    label += f" {confidence:.2f}"
                
                font = cv2.FONT_HERSHEY_SIMPLEX
                font_scale = 0.8
                thickness = 2
                (text_w, text_h), _ = cv2.getTextSize(label, font, font_scale, thickness)
                
                label_x = x1
                label_y = y1 - 10
                if label_y < 0:
                    label_y = y2 + text_h + 10
                
                cv2.rectangle(img, (label_x, label_y - text_h - 5), 
                            (label_x + text_w + 10, label_y + 5), color, -1)
                cv2.putText(img, label, (label_x + 5, label_y), 
                        font, font_scale, (255, 255, 255), thickness)
            
            return img
            
        except Exception as e:
            print(f"❌ draw_tracking_bbox error: {e}")
            import traceback
            traceback.print_exc()
            return image

    def preprocess_image(self, image):
        """Preprocess for classifier model"""
        transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], 
                               std=[0.229, 0.224, 0.225])
        ])
        
        if isinstance(image, str):
            image = Image.open(image).convert('RGB')
        elif isinstance(image, np.ndarray):
            image = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        elif isinstance(image, bytes):
            image = Image.open(BytesIO(image)).convert('RGB')
            
        image_tensor = transform(image).unsqueeze(0)
        return image_tensor.to(self.device)

# Singleton instance
model = HandGestureModel('model/best.pt', model_type='yolo')