"""
Hand Gesture Shutdown Program
Detects hand gestures via webcam and triggers system shutdown when Middle Finger is shown
Uses contour detection for hand detection
"""

import cv2
import numpy as np
import mediapipe as mp



class HandGestureShutdown:
    def __init__(self, gesture_hold_time=0.0, trigger_gesture="Middle Finger"):
        """
        Initialize the hand gesture shutdown detector
        
        Args:
            gesture_hold_time: Time in seconds the gesture must be held to trigger shutdown
            trigger_gesture: Exact gesture name that is allowed to trigger shutdown
        """
        # Gesture detection
        self.gesture_hold_time = gesture_hold_time
        self.trigger_gesture = trigger_gesture
        
        # Video capture
        self.cap = None
        self.running = True

        # MediaPipe hand tracking (primary, if installed)
        self.use_mediapipe = mp is not None and hasattr(mp, "solutions")
        if self.use_mediapipe and mp is not None:
            self.mp_hands = mp.solutions.hands
            self.mp_draw = mp.solutions.drawing_utils
            self.hands = self.mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=1,
                model_complexity=1,
                min_detection_confidence=0.6,
                min_tracking_confidence=0.6,
            )
        else:
            self.mp_hands = None
            self.mp_draw = None
            self.hands = None
        
    def detect_hand_contours(self, frame):
        """
        Detect hand using skin color segmentation
        
        Args:
            frame: Input frame
            
        Returns:
            List of contours and the filtered frame
        """
        # Convert to HSV for better skin detection
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        
        # Define range for skin color in HSV
        lower_skin = np.array([0, 20, 70], dtype=np.uint8)
        upper_skin = np.array([20, 255, 255], dtype=np.uint8)
        
        # Create mask
        mask = cv2.inRange(hsv, lower_skin, upper_skin)
        
        # Also check for other skin tone ranges
        lower_skin2 = np.array([160, 20, 70], dtype=np.uint8)
        upper_skin2 = np.array([180, 255, 255], dtype=np.uint8)
        mask2 = cv2.inRange(hsv, lower_skin2, upper_skin2)
        mask = cv2.bitwise_or(mask, mask2)
        
        # Apply morphological operations
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        
        # Find contours
        contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        
        return contours, mask

    def draw_hand_skeleton(self, frame, contour):
        """
        Draw a lightweight hand skeleton approximation from contour geometry.

        Args:
            frame: Output frame to draw on
            contour: Hand contour
        """
        if contour is None or len(contour) < 5:
            return

        # Draw palm center as a joint marker.
        moments = cv2.moments(contour)
        if moments["m00"] != 0:
            cx = int(moments["m10"] / moments["m00"])
            cy = int(moments["m01"] / moments["m00"])
            center = (cx, cy)
            cv2.circle(frame, center, 6, (0, 255, 255), -1)
        else:
            return

        # Use convexity-defect end-points as fingertip candidates.
        hull_indices = cv2.convexHull(contour, returnPoints=False)
        if hull_indices is None or len(hull_indices) < 4:
            return

        defects = cv2.convexityDefects(contour, hull_indices)
        if defects is None:
            return

        fingertip_candidates = []
        for i in range(defects.shape[0]):
            s, e, f, d = defects[i, 0]
            start = tuple(contour[s][0])
            end = tuple(contour[e][0])

            # Keep deeper defects only; they usually correspond to finger gaps.
            if d > 1200:
                fingertip_candidates.append(start)
                fingertip_candidates.append(end)

        if not fingertip_candidates:
            return

        # De-duplicate nearby fingertip points.
        unique_tips = []
        for p in fingertip_candidates:
            if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > 25 ** 2 for q in unique_tips):
                unique_tips.append(p)

        # Keep points that look like fingertips (above palm center and reasonably far).
        fingertip_points = []
        for p in unique_tips:
            dist = np.hypot(p[0] - center[0], p[1] - center[1])
            if p[1] < center[1] and dist > 45:
                fingertip_points.append((int(p[0]), int(p[1])))

        if not fingertip_points:
            return

        # Limit to top 5 fingertips by distance from palm center.
        fingertip_points.sort(
            key=lambda p: np.hypot(p[0] - center[0], p[1] - center[1]),
            reverse=True
        )
        fingertip_points = fingertip_points[:5]

        # Draw finger bones and joints.
        for tip in fingertip_points:
            cv2.line(frame, center, tip, (0, 200, 255), 2)
            cv2.circle(frame, tip, 5, (0, 140, 255), -1)

        # Connect fingertips left-to-right for a cleaner hand arc.
        fingertip_points.sort(key=lambda p: p[0])
        for i in range(len(fingertip_points) - 1):
            cv2.line(frame, fingertip_points[i], fingertip_points[i + 1], (255, 200, 0), 1)

    def get_hand_like_contour(self, contours, frame_shape):
        """
        Pick the most hand-like contour and reject large face/torso skin blobs.

        Args:
            contours: All skin contours
            frame_shape: Current frame shape

        Returns:
            Contour or None
        """
        if not contours:
            return None

        h, w = frame_shape[:2]
        frame_area = h * w
        best = None
        best_score = -1

        for contour in contours:
            area = cv2.contourArea(contour)
            if area < 2500 or area > frame_area * 0.20:
                continue

            x, y, cw, ch = cv2.boundingRect(contour)
            aspect = cw / float(ch) if ch > 0 else 0
            if aspect < 0.25 or aspect > 2.2:
                continue

            hull = cv2.convexHull(contour)
            hull_area = cv2.contourArea(hull)
            if hull_area <= 0:
                continue

            solidity = area / hull_area
            # Hands usually have lower solidity than face/torso blobs because of fingers.
            if solidity > 0.92:
                continue

            # Prefer bigger eligible contour that also has some concavity.
            score = area * (1.0 - solidity + 0.2)
            if score > best_score:
                best_score = score
                best = contour

        return best
    
    def get_finger_states(self, hand_landmarks):
        """
        Return finger extension states from MediaPipe landmarks.
        """
        lm = hand_landmarks.landmark

        # For index/middle/ring/pinky, tip above pip in image coordinates means extended.
        index_up = lm[8].y < lm[6].y
        middle_up = lm[12].y < lm[10].y
        ring_up = lm[16].y < lm[14].y
        pinky_up = lm[20].y < lm[18].y

        # Thumb is treated as extended if tip is clearly farther from wrist than IP joint.
        thumb_tip_dist = np.hypot(lm[4].x - lm[0].x, lm[4].y - lm[0].y)
        thumb_ip_dist = np.hypot(lm[3].x - lm[0].x, lm[3].y - lm[0].y)
        thumb_up = thumb_tip_dist > thumb_ip_dist * 1.15

        return {
            "thumb": thumb_up,
            "index": index_up,
            "middle": middle_up,
            "ring": ring_up,
            "pinky": pinky_up,
        }

    def detect_gesture_mediapipe(self, hand_landmarks):
        """
        Detect middle finger gesture using MediaPipe landmarks.
        """
        fingers = self.get_finger_states(hand_landmarks)

        # Only middle finger should be up.
        middle_finger = (
            not fingers["thumb"]
            and not fingers["index"]
            and fingers["middle"]
            and not fingers["ring"]
            and not fingers["pinky"]
        )
        if middle_finger:
            return "Middle Finger"

        return None
    
    def shutdown_computer(self):
        """Trigger system shutdown (disabled during testing)."""
        print("\n" + "="*50)
        print("SHUTDOWN INITIATED!")
        print("="*50)
        # ---------------------------------------------------------------
        # TEST MODE — remove or comment out the line below to disable it
        print("TEST MODE: Shutdown command skipped.")
        # ---------------------------------------------------------------

        # ENABLE SHUTDOWN (be careful!) ---------------------------------
        # uncomment the lines below
        #import os
        # uncomment ONE line below based on your OS:
        # os.system("shutdown /s /t 1")      # Windows
        # os.system("sudo shutdown -h now")  # macOS / Linux
        # ---------------------------------------------------------------
    
    def shutdown_with_confirmation(self):
        """Shutdown when confirmed by gesture hold"""
        print("\n" + "="*50)
        print(f"SYSTEM SHUTDOWN TRIGGERED BY: {self.trigger_gesture}")
        print("="*50)
        self.shutdown_computer()
    
    def run(self):
        """Main loop to capture video and detect gestures"""
        self.cap = cv2.VideoCapture(0)
        
        if not self.cap.isOpened():
            print("Error: Could not open webcam")
            return
        
        print("Hand Gesture Shutdown Program Started")
        print("="*50)
        print(f"Gesture to trigger shutdown: {self.trigger_gesture}")
        print("Instant trigger enabled")
        if self.use_mediapipe:
            print("Detection mode: MediaPipe landmarks (high accuracy)")
        else:
            print("Detection mode: Contour fallback (install mediapipe for higher accuracy)")
        print("Press 'Q' to quit")
        print("="*50 + "\n")
        
        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                break
            
            # Flip for selfie view
            frame = cv2.flip(frame, 1)
            
            gesture_detected = False
            gesture_text = ""

            if (
                self.use_mediapipe
                and self.hands is not None
                and self.mp_draw is not None
                and self.mp_hands is not None
            ):
                hands = self.hands
                mp_draw = self.mp_draw
                mp_hands = self.mp_hands
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = hands.process(rgb)

                if results.multi_hand_landmarks:
                    hand_landmarks = results.multi_hand_landmarks[0]
                    mp_draw.draw_landmarks(
                        frame,
                        hand_landmarks,
                        mp_hands.HAND_CONNECTIONS,
                        mp_draw.DrawingSpec(color=(0, 255, 255), thickness=2, circle_radius=3),
                        mp_draw.DrawingSpec(color=(255, 180, 0), thickness=2, circle_radius=2),
                    )

                    detected_gesture = self.detect_gesture_mediapipe(hand_landmarks)
                    if detected_gesture == self.trigger_gesture:
                        gesture_detected = True
                        gesture_text = detected_gesture
                        self.shutdown_with_confirmation()
                        break
            else:
                # Fallback: contour-based detection when mediapipe is unavailable.
                contours, _ = self.detect_hand_contours(frame)
                hand_contour = self.get_hand_like_contour(contours, frame.shape)
                if hand_contour is not None:
                    self.draw_hand_skeleton(frame, hand_contour)
            
            # Display status
            if gesture_detected:
                cv2.putText(frame, f"Gesture: {gesture_text}", 
                           (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            else:
                cv2.putText(frame, "No gesture detected", 
                           (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 2)
            
            # Show frame
            cv2.imshow("Hand Gesture Shutdown", frame)
            
            # Handle key press
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("Exiting program...")
                self.running = False
        
        self.cleanup()
    
    def cleanup(self):
        """Clean up resources"""
        if self.hands is not None:
            self.hands.close()
        if self.cap:
            self.cap.release()
        cv2.destroyAllWindows()
        print("Program terminated.")


if __name__ == "__main__":
    detector = HandGestureShutdown(gesture_hold_time=0.0)
    detector.run()
