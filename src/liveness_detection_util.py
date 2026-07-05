import cv2
import time
import os

import numpy as np
import math
from scipy.spatial import distance as dist 

from models.m6.model import M6FaceAntiSpoofing

import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

# Create an FaceDetector object.
base_options = python.BaseOptions(model_asset_path='detector.tflite',
                                  )
options = vision.FaceDetectorOptions(base_options=base_options)
face_detector = vision.FaceDetector.create_from_options(options)

# Passive Liveness Detection Model
spoof_detector = M6FaceAntiSpoofing()

left_eye_horizontal_idx    = (33, 133)
left_eye_vertical_pair_idx = [(144, 159), (145, 158)]

right_eye_horizontal_idx    = (263, 362)
right_eye_vertical_pair_idx = [(374, 385), (373, 386)]


def calculate_euclidean_dist_two_landmark(point1, point2):
    point1 = (point1.x, point1.y)
    point2 = (point2.x, point2.y)
    
    return dist.euclidean(point1, point2)


def calculate_horizontal_distance(horizontal_distances, K):
    if len(horizontal_distances) == 0:
        return None
    
    top_k_dist_values = sorted(horizontal_distances, reverse=True)[:K]
    return np.mean(top_k_dist_values)


def calculate_EAR(landmarks, eye_h_idx, eye_v_pair_idx, K, horizontal_distances):
    eye_h_idx = [(landmarks[i].x, landmarks[i].y) for i in eye_h_idx]
    
    eye_v_idx1 = [(landmarks[i].x, landmarks[i].y) for i in eye_v_pair_idx[0]]
    eye_v_idx2 = [(landmarks[i].x, landmarks[i].y) for i in eye_v_pair_idx[1]]
    
    # calculate horizontal distance
    horizontal_dist = dist.euclidean(eye_h_idx[0], eye_h_idx[1])
    vertical_dist1  = dist.euclidean(eye_v_idx1[0], eye_v_idx1[1])
    vertical_dist2  = dist.euclidean(eye_v_idx2[0], eye_v_idx2[1])
    
    horizontal_distances.append(horizontal_dist)
    dynamic_horizontal_distance = calculate_horizontal_distance(horizontal_distances, K)
    
    ear = (vertical_dist1 + vertical_dist2) / (2.0 * dynamic_horizontal_distance)
        
    return ear


def _enlarge_bbox(x1, y1, x2, y2, frame_width, frame_height, percentage=0.25):
    center_x = (x2 + x1) // 2
    center_y = (y2 + y1) // 2


    old_box_width = x2 - x1
    old_box_height = y2 - y1

    new_box_width = (1+percentage) * old_box_width
    new_box_height = (1+percentage) * old_box_height

    new_x1 = int(center_x - new_box_width//2)
    new_x2 = int(center_x + new_box_width//2)

    new_y1 = int(center_y - new_box_height//2)
    new_y2 = int(center_y + new_box_height//2)

    new_x1 = max(0, new_x1)
    new_x2 = min(frame_width, new_x2)

    new_y1 = max(0, new_y1)
    new_y2 = min(frame_height, new_y2)

    return new_x1, new_y1, new_x2, new_y2


def _predict_frame(frame, writer, REAL_THRESHOLD):
    is_blink = False
    pred = 0

    # get the frame size
    frame_height = frame.shape[0]
    frame_width = frame.shape[1]
    frame_size = frame_width, frame_height

    # find the faces using the face mesh model
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame)


    # STEP 4: Detect faces in the input image.
    detections = face_detector.detect(image).detections
    
    if detections:  # process the frame only if at least a face is found
        bounding_box = detections[0].bounding_box
        
        x1 = bounding_box.origin_x
        x2 = x1 + bounding_box.width

        y1 = bounding_box.origin_y
        y2 = y1 + bounding_box.height
        
        bbox = _enlarge_bbox(x1, y1, x2, y2, frame_width, frame_height)

        x1, y1, x2, y2 = bbox

        pred = spoof_detector.get_real_score(frame, bbox)
        # np.save("frame.npy", frame[y1:y2, x1:x2])
        label = int(pred <= REAL_THRESHOLD)
        
        # Determine color based on the prediction
        if pred > REAL_THRESHOLD:
            color = (0, 255, 0)  # Green for live
            res_text = f"REAL {pred:.2f}"
        else:
            color = (0, 0, 255)  # Red for spoof
            res_text = f"FAKE {pred:.2f}"
        
        # Draw the bounding box and the text on the frame
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)  # 2 is the thickness
        cv2.putText(
            frame,
            res_text,
            (x1, y1 - 10),  # Position text above the bounding box
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,  # Font scale
            color,
            2  # Thickness of text
        )

        # Write the frame with bounding box and text to the output video
        writer.write(frame)

        return {'found': True, 'pred': pred, }
    
    else:
        return {'found': False, 'pred': 0, }


def predict(path, REAL_THRESHOLD=0.85):
    # MediaPipe Face Mesh Setup (for blink test)
    mp_face_mesh = mp.solutions.face_mesh
    face_mesh = mp_face_mesh.FaceMesh(min_detection_confidence=0.5, min_tracking_confidence=0.5)

    cap = cv2.VideoCapture(path)

    if not cap.isOpened():  # if the camera can't be opened exit the program
        print("Cannot open camera")
        exit()
    CAP_FPS = cap.get(cv2.CAP_PROP_FPS)
    
    # spoof
    frame_width = int(cap.get(3))
    frame_height = int(cap.get(4))
    frame_size = (frame_width, frame_height)

    # Define the path to the results folder
    results_folder = "results"
    
    # Create the folder if it does not exist
    if not os.path.exists(results_folder):
        os.makedirs(results_folder)


    fourcc = cv2.VideoWriter_fourcc(*'MJPG')
    writer = cv2.VideoWriter("results/out.avi", fourcc, CAP_FPS, (frame_width, frame_height))
    # writer = cv2.VideoWriter(output_path, fourcc, CAP_FPS, (frame_width, frame_height))

    i = 0
    time.sleep(0.01) # To prevent zero division error when calculating the FPS
    
    # REAL_THRESHOLD = 0.8
    LIVENESS_RATIO_THRESHOLD = 0.75
    FACE_FOUND_RATIO_THRESHOLD = 0.25
    
    # Blink Test Parameters
    K = 15  # Number of top EAR values to maintain for baseline
    BLINK_FRAMES = 3  # Number of consecutive frames to consider a blink
    blink_count = 0
    frame_counter = 0
    threshold=0.85
    blink_detected = False  # Track if a blink is detected in the current frame

    predictions = []
    ear_readings = []
    left_horizontal_distances = []
    right_horizontal_distances = []
    top_k_ear_values = []
    blink_threshold_list = []

    min_left_right_dist = None
    max_left_right_dist = None

    min_up_down_dist = None
    max_up_down_dist = None

    start_time = time.time()

    while True:  # infinite loop for webcam video capture

        ret, frame = cap.read()  # read a frame from the webcam

        if not ret:  # if a frame can't be read, exit the program
            print("Can't receive frame from camera/stream end")
            break

        # start the tick counter for computing the processing time for each frame
        e1 = cv2.getTickCount()

        ### Passive livess detection
        prediction = _predict_frame(frame, writer, REAL_THRESHOLD)
        predictions.append(prediction)

        ### Blink test
        # Detect face landmarks
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = face_mesh.process(frame_rgb)

        if results.multi_face_landmarks:
            for face_landmarks in results.multi_face_landmarks:
                h, w, _ = frame.shape

                # for head tilt detection
                point1 = face_landmarks.landmark[33]
                point2 = face_landmarks.landmark[263]
                left_right_diff = calculate_euclidean_dist_two_landmark(point1, point2)
                
                if min_left_right_dist is None:
                    min_left_right_dist = left_right_diff
                    max_left_right_dist = left_right_diff
                elif left_right_diff < min_left_right_dist:
                    min_left_right_dist = left_right_diff
                elif left_right_diff > max_left_right_dist:
                    max_left_right_dist = left_right_diff

                point1 = face_landmarks.landmark[168]
                point2 = face_landmarks.landmark[1]
                up_down_diff = calculate_euclidean_dist_two_landmark(point1, point2)
                
                if min_up_down_dist is None:
                    min_up_down_dist = up_down_diff
                    max_up_down_dist = up_down_diff
                elif up_down_diff < min_up_down_dist:
                    min_up_down_dist = up_down_diff
                elif up_down_diff > max_up_down_dist:
                    max_up_down_dist = up_down_diff
                    
                # EAR Calculation
                left_ear = calculate_EAR(face_landmarks.landmark, left_eye_horizontal_idx, 
                                         left_eye_vertical_pair_idx, K, left_horizontal_distances)
                right_ear = calculate_EAR(face_landmarks.landmark, right_eye_horizontal_idx, 
                                          right_eye_vertical_pair_idx, K, right_horizontal_distances)
                
                ear = (left_ear + right_ear) / 2.0
                ear_readings.append(ear)

                # Update top K EAR values
                top_k_ear_values.append(ear)
                top_k_ear_values = sorted(top_k_ear_values, reverse=True)[:K]
                dynamic_baseline = np.mean(top_k_ear_values)

                # Calculate blink threshold
                blink_threshold = threshold * dynamic_baseline
                blink_threshold_list.append(blink_threshold)

                # Blink Detection
                if ear < blink_threshold:
                    frame_counter += 1
                else:
                    if frame_counter >= BLINK_FRAMES:
                        blink_count += 1
                        blink_detected = True  # Mark blink detected for this frame
                    frame_counter = 0
                
                # Annotate the frame
                cv2.putText(frame, f"EAR: {ear:.2f}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                cv2.putText(frame, f"Threshold: {blink_threshold:.2f}", (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                cv2.putText(frame, f"Blinks: {blink_count}", (10, 110), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)

                # Annotate "Blink Detected!" if a blink occurred
                if blink_detected:
                    cv2.putText(frame, "Blink Detected!", (w // 3, h // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 3)
                    blink_detected = False  # Reset blink detection for the next 
                
                writer.write(frame)
    
    # # Finalize ongoing blinks
    # if frame_counter >= BLINK_FRAMES:
    #     blink_count += 1

    finish_time = time.time()
    
    head_left_right_gaze_ratio = min_left_right_dist / max_left_right_dist
    if (head_left_right_gaze_ratio) < 0.9:
        head_left_right_gaze = True
    else:
        head_left_right_gaze = False

    head_up_down_gaze_ratio = min_up_down_dist / max_up_down_dist
    if (head_up_down_gaze_ratio) < 0.9:
        head_up_down_gaze = True
    else:
        head_up_down_gaze = False
    

    found_predictions =  [p['pred'] for p in predictions if p['found']]
    len_predictions = len(predictions)
    len_found_predictions = len(found_predictions)
    found_ratio = len_found_predictions / len_predictions
    found_pass =  found_ratio > FACE_FOUND_RATIO_THRESHOLD
    real_ratio = math.fsum([p > REAL_THRESHOLD for p in found_predictions]) / len_found_predictions if len_found_predictions != 0 else 0
    real_pass = real_ratio > LIVENESS_RATIO_THRESHOLD
    overall_pass = found_pass and real_pass and blink_count > 0 and (not head_left_right_gaze) and (not head_up_down_gaze)

    cap.release()
    writer.release()

    n_frames = len_predictions
    n_seconds = float(n_frames) / float(CAP_FPS) # in seconds
    inference_time = finish_time - start_time
    res = {
        'n_frames': len_predictions, 
        'n_seconds': n_seconds,
        'inference_time': inference_time,
        'real_ratio': real_ratio,
        'found_ratio': found_ratio,
        'real_threshold': LIVENESS_RATIO_THRESHOLD,
        'found_threshold': FACE_FOUND_RATIO_THRESHOLD,
        'real_pass': real_pass,
        'found_pass': found_pass,
        'blink_count': blink_count,
        'head_up_down_gaze': head_up_down_gaze,
        # 'head_left_right_gaze_ratio': head_left_right_gaze_ratio,
        'head_left_right_gaze': head_left_right_gaze,
        # 'head_up_down_gaze_ratio': head_up_down_gaze_ratio,
        # "ear_readings": ear_readings,
        # "blink_threshold_list": blink_threshold_list,
        'overall_pass': overall_pass,
        'predictions': predictions
        }
    return res