import time
import cv2
import numpy as np
import mediapipe as mp

from Eye_Dector_Module import EyeDetector as EyeDet
from Pose_Estimation_Module import HeadPoseEstimator as HeadPoseEst

from models.m6.model import M6FaceAntiSpoofing
from configs import COLOR_FAKE, COLOR_REAL, COLOR_UNKNOWN, MIN_BLINK_PER_MIN, MIN_REAL_RATIO, REAL_THRESHOLD

from mediapipe.tasks import python
from mediapipe.tasks.python import vision

import math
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

def _get_landmarks(lms):
    surface = 0
    for lms0 in lms:
        landmarks = [np.array([point.x, point.y, point.z]) \
                        for point in lms0.landmark]

        landmarks = np.array(landmarks)

        landmarks[landmarks[:, 0] < 0., 0] = 0.
        landmarks[landmarks[:, 0] > 1., 0] = 1.
        landmarks[landmarks[:, 1] < 0., 1] = 0.
        landmarks[landmarks[:, 1] > 1., 1] = 1.

        dx = landmarks[:, 0].max() - landmarks[:, 0].min()
        dy = landmarks[:, 1].max() - landmarks[:, 1].min()
        new_surface = dx * dy
        if new_surface > surface:
            biggest_face = landmarks
    
    return biggest_face

detector = mp.solutions.face_mesh.FaceMesh(static_image_mode=False,
                                            min_detection_confidence=0.5,
                                            min_tracking_confidence=0.5,
                                            refine_landmarks=False)

# STEP 2: Create an FaceDetector object.
base_options = python.BaseOptions(model_asset_path='detector.tflite',
                                  )
options = vision.FaceDetectorOptions(base_options=base_options)
face_detector = vision.FaceDetector.create_from_options(options)


# instantiation of the eye detector and pose estimator objects
show_eye_proc = True
show_axis = True
Eye_det = EyeDet(show_processing=show_eye_proc)

Head_pose = HeadPoseEst(show_axis=show_axis)

spoof_detector = M6FaceAntiSpoofing()

def _predict(frame):
    is_blink = False
    pred = 0
    
    blink_threshold = 0.25

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # get the frame size
    frame_height = frame.shape[0]
    frame_width = frame.shape[1]
    frame_size = frame_width, frame_height

    # apply a bilateral filter to lower noise but keep frame details. create a 3D matrix from gray image to give it to the model
    gray = np.expand_dims(cv2.bilateralFilter(gray, 5, 10, 10), axis=2)
    gray = np.concatenate([gray, gray, gray], axis=2)

    # find the faces using the face mesh model
    lms = detector.process(gray).multi_face_landmarks
    
    if lms:  # process the frame only if at least a face is found

        # getting face landmarks and then take only the bounding box of the biggest face
        landmarks = _get_landmarks(lms)     

        # TODO: make into proper function
        xs = landmarks[:, 0]
        ys = landmarks[:, 1]

        y1 = int(frame_height * np.min(ys))
        y2 = int(frame_height * np.max(ys))

        x1 = int(frame_width * np.min(xs))
        x2 = int(frame_width * np.max(xs))

        
        bbox = _enlarge_bbox(x1, y1, x2, y2, frame_width, frame_height)

        x1, y1, x2, y2 = bbox

        pred = spoof_detector.get_real_score(frame, bbox)
        # np.save("frame.npy", frame[y1:y2, x1:x2])
        label = int(pred <= 0.5)
        # if pred is not None:
        #     # (x1, y1, x2, y2), label, score = pred
        #     if label == 0:
        #         if pred > REAL_THRESHOLD:
        #             res_text = "REAL      {:.2f}".format(pred)
        #             color = COLOR_REAL
        #         else:
        #             res_text = "unknown"
        #             color = COLOR_UNKNOWN

        #     else:
        #         res_text = "FAKE      {:.2f}".format(pred)
        #         color = COLOR_FAKE

        #     cv2.rectangle(frame, (x1, y1), (x2, y2), color, rec_width)
        #     cv2.putText(
        #         frame,
        #         res_text,
        #         (x1, y1 - txt_offset),
        #         cv2.FONT_HERSHEY_COMPLEX,
        #         (x2 - x1) / 250,
        #         color,
        #         txt_width,
        #     )

        # compute the EAR score of the eyes
        ear = Eye_det.get_EAR(frame=gray, landmarks=landmarks)

        # compute the head pose
        frame_det, roll, pitch, yaw = Head_pose.get_pose(
            frame=frame, landmarks=landmarks, frame_size=frame_size)
        
        # if the head pose estimation is successful, show the results
        if frame_det is not None:
            frame = frame_det

        # show the real-time EAR score
        if ear is not None:
            # cv2.putText(frame, "EAR:" + str(round(ear, 3)), (10, 50),
            #             cv2.FONT_HERSHEY_PLAIN, 2, (0, 0, 0), 1, cv2.LINE_AA)
            if ear <= blink_threshold:
                is_blink = True
           
        return {'found': True, 'pred': pred, }
    
    else:
        return {'found': False, 'pred': 0, }

def _predict_new(frame):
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
        label = int(pred <= 0.75)
        # if pred is not None:
        #     # (x1, y1, x2, y2), label, score = pred
        #     if label == 0:
        #         if pred > REAL_THRESHOLD:
        #             res_text = "REAL      {:.2f}".format(pred)
        #             color = COLOR_REAL
        #         else:
        #             res_text = "unknown"
        #             color = COLOR_UNKNOWN

        #     else:
        #         res_text = "FAKE      {:.2f}".format(pred)
        #         color = COLOR_FAKE

        #     cv2.rectangle(frame, (x1, y1), (x2, y2), color, rec_width)
        #     cv2.putText(
        #         frame,
        #         res_text,
        #         (x1, y1 - txt_offset),
        #         cv2.FONT_HERSHEY_COMPLEX,
        #         (x2 - x1) / 250,
        #         color,
        #         txt_width,
        #     )


        return {'found': True, 'pred': pred, }
    
    else:
        return {'found': False, 'pred': 0, }


def _predict_mediapipe_only(frame):
    is_blink = False
    pred = 0
    
    blink_threshold = 0.25

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # get the frame size
    frame_height = frame.shape[0]
    frame_width = frame.shape[1]
    frame_size = frame_width, frame_height

    # apply a bilateral filter to lower noise but keep frame details. create a 3D matrix from gray image to give it to the model
    gray = np.expand_dims(cv2.bilateralFilter(gray, 5, 10, 10), axis=2)
    gray = np.concatenate([gray, gray, gray], axis=2)

    # find the faces using the face mesh model
    lms = detector.process(gray).multi_face_landmarks
    
    if lms:  # process the frame only if at least a face is found

        # getting face landmarks and then take only the bounding box of the biggest face
        landmarks = _get_landmarks(lms)     

        # TODO: make into proper function
        xs = landmarks[:, 0]
        ys = landmarks[:, 1]

        y1 = int(frame_height * np.min(ys))
        y2 = int(frame_height * np.max(ys))

        x1 = int(frame_width * np.min(xs))
        x2 = int(frame_width * np.max(xs))

        
        bbox = _enlarge_bbox(x1, y1, x2, y2, frame_width, frame_height)

        x1, y1, x2, y2 = bbox

     
           
        return {'found': True, 'pred': 0, }
    
    else:
        return {'found': False, 'pred': 0, }
    
def _predict_spoof_only(frame):
    is_blink = False
    pred = 0
    
    blink_threshold = 0.25


    bbox = (77, 61, 193, 199)

    pred = spoof_detector.get_real_score(frame, bbox)
    # np.save("frame.npy", frame[y1:y2, x1:x2])
        
    return {'found': True, 'pred': pred, }



def predict(path):
    cap = cv2.VideoCapture(path)

    if not cap.isOpened():  # if the camera can't be opened exit the program
        print("Cannot open camera")
        exit()
    CAP_FPS = cap.get(cv2.CAP_PROP_FPS)
    
    # spoof
    frame_width = int(cap.get(3))
    frame_height = int(cap.get(4))
    frame_size = (frame_width, frame_height)
    print("Frame size  :", frame_size)
    # process frames
    rec_width = max(1, int(frame_width / 240))
    txt_offset = int(frame_height / 50)
    txt_width = max(1, int(frame_width / 480))


    fourcc = cv2.VideoWriter_fourcc(*'MJPG')
    writer = cv2.VideoWriter("results/out.avi", fourcc, CAP_FPS, (frame_width, frame_height))

    i = 0
    time.sleep(0.01) # To prevent zero division error when calculating the FPS
    
    blink_counter = 0
    blink_cross = False
    blink_threshold = 0.25

    real_counter = 0
    label = None

    while True:  # infinite loop for webcam video capture

        ret, frame = cap.read()  # read a frame from the webcam

        if not ret:  # if a frame can't be read, exit the program
            print("Can't receive frame from camera/stream end")
            break

        #  # if the frame comes from webcam, flip it so it looks like a mirror.
        # if args.camera == 0:
        #     frame = cv2.flip(frame, 2)

        # start the tick counter for computing the processing time for each frame
        e1 = cv2.getTickCount()

        # frame = _predict(frame)
        # transform the BGR frame in grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # get the frame size
        frame_size = frame.shape[1], frame.shape[0]

        # apply a bilateral filter to lower noise but keep frame details. create a 3D matrix from gray image to give it to the model
        gray = np.expand_dims(cv2.bilateralFilter(gray, 5, 10, 10), axis=2)
        gray = np.concatenate([gray, gray, gray], axis=2)

        # find the faces using the face mesh model
        lms = detector.process(gray).multi_face_landmarks
        
        if lms:  # process the frame only if at least a face is found

            # getting face landmarks and then take only the bounding box of the biggest face
            landmarks = _get_landmarks(lms)     

            # TODO: make into proper function
            xs = landmarks[:, 0]
            ys = landmarks[:, 1]

            y1 = int(frame_height * np.min(ys))
            y2 = int(frame_height * np.max(ys))

            x1 = int(frame_width * np.min(xs))
            x2 = int(frame_width * np.max(xs))

            
            bbox = _enlarge_bbox(x1, y1, x2, y2, frame_width, frame_height)

            x1, y1, x2, y2 = bbox

            pred = spoof_detector.get_real_score(frame, bbox)
            # np.save("frame.npy", frame[y1:y2, x1:x2])
            label = int(pred <= 0.5)
            # if pred is not None:
            #     # (x1, y1, x2, y2), label, score = pred
            #     if label == 0:
            #         if pred > REAL_THRESHOLD:
            #             res_text = "REAL      {:.2f}".format(pred)
            #             color = COLOR_REAL
            #         else:
            #             res_text = "unknown"
            #             color = COLOR_UNKNOWN

            #     else:
            #         res_text = "FAKE      {:.2f}".format(pred)
            #         color = COLOR_FAKE

            #     cv2.rectangle(frame, (x1, y1), (x2, y2), color, rec_width)
            #     cv2.putText(
            #         frame,
            #         res_text,
            #         (x1, y1 - txt_offset),
            #         cv2.FONT_HERSHEY_COMPLEX,
            #         (x2 - x1) / 250,
            #         color,
            #         txt_width,
            #     )

            # compute the EAR score of the eyes
            ear = Eye_det.get_EAR(frame=gray, landmarks=landmarks)

            # compute the head pose
            frame_det, roll, pitch, yaw = Head_pose.get_pose(
                frame=frame, landmarks=landmarks, frame_size=frame_size)
            
            # if the head pose estimation is successful, show the results
            if frame_det is not None:
                frame = frame_det

            # show the real-time EAR score
            if ear is not None:
                # cv2.putText(frame, "EAR:" + str(round(ear, 3)), (10, 50),
                #             cv2.FONT_HERSHEY_PLAIN, 2, (0, 0, 0), 1, cv2.LINE_AA)
                
                if not blink_cross:
                    if ear <= blink_threshold:
                        blink_counter += 1
                        blink_cross = True
                        print(f"Current Blink: {blink_counter}")

                else:
                    if ear > blink_threshold:
                        blink_cross = False
        if label == 0:
            real_counter += 1

        i += 1

    CLIP_LENGTH_SECS = i / CAP_FPS
    shown_texts = []
    blink_required = int(np.ceil(CLIP_LENGTH_SECS / 60 * MIN_BLINK_PER_MIN))
    shown_texts.append(f"TOTAL NUMBER OF BLINKS: {blink_counter}")
    shown_texts.append(f"BLINKS REQUIRED: {blink_required}")
    
    blink_pass = blink_counter >= blink_required

    shown_texts.append("")
    # spoof logic
    real_ratio = real_counter / i
    shown_texts.append(f"REAL RATIO: {real_ratio}")
    shown_texts.append(f"MINIMUM REAL RATIO: {MIN_REAL_RATIO}")
    real_pass = real_ratio >= MIN_REAL_RATIO

    shown_texts.append("")
    shown_texts.append(f"{blink_pass=}")
    shown_texts.append(f"{real_pass=}")

    shown_texts.append("")
    shown_texts.append(f'FINAL DECISION: {"REAL" if (blink_pass and real_pass) else "FAKE"}')

    font = cv2.FONT_HERSHEY_SIMPLEX
    black_frame_times = 3 * 30
    black_frames = np.ones((black_frame_times, frame_height, frame_width, 3), dtype=np.uint8)
    for black_frame in black_frames:

        offset = 0
        for _, word in enumerate(shown_texts):
            offset += int(frame_height / len(shown_texts)) - 10
            cv2.putText(black_frame, word, (20, offset), font, 1, (0, 255, 0), 3)
        writer.write(black_frame)

    for word in shown_texts:
        print(word)

    cap.release()


    return blink_pass and real_pass
    
# predict(r"C:\Users\asus\Pictures\Camera Roll\demo2\real.mp4")

def predict2(path):
    cap = cv2.VideoCapture(path)

    if not cap.isOpened():  # if the camera can't be opened exit the program
        print("Cannot open camera")
        exit()
    CAP_FPS = cap.get(cv2.CAP_PROP_FPS)
    
    # spoof
    frame_width = int(cap.get(3))
    frame_height = int(cap.get(4))
    frame_size = (frame_width, frame_height)


    fourcc = cv2.VideoWriter_fourcc(*'MJPG')
    writer = cv2.VideoWriter("results/out.avi", fourcc, CAP_FPS, (frame_width, frame_height))

    i = 0
    time.sleep(0.01) # To prevent zero division error when calculating the FPS
    
    REAL_THRESHOLD = 0.5
    LIVENESS_RATIO_THRESHOLD = 0.75
    FACE_FOUND_RATIO_THRESHOLD = 0.25
    
    blink_counter = 0
    real_counter = 0
    label = None

    predictions = []
    start_time = time.time()
    while True:  # infinite loop for webcam video capture

        ret, frame = cap.read()  # read a frame from the webcam

        if not ret:  # if a frame can't be read, exit the program
            print("Can't receive frame from camera/stream end")
            break

        #  # if the frame comes from webcam, flip it so it looks like a mirror.
        # if args.camera == 0:
        #     frame = cv2.flip(frame, 2)

        # start the tick counter for computing the processing time for each frame
        e1 = cv2.getTickCount()

        # frame = _predict(frame)
        # transform the BGR frame in grayscale
        prediction = _predict_new(frame)
        predictions.append(prediction)

    finish_time = time.time()
    


    found_predictions =  [p['pred'] for p in predictions if p['found']]
    len_predictions = len(predictions)
    len_found_predictions = len(found_predictions)
    found_ratio = len_found_predictions / len_predictions
    found_pass =  found_ratio > FACE_FOUND_RATIO_THRESHOLD
    real_ratio = math.fsum([p > REAL_THRESHOLD for p in found_predictions]) / len_found_predictions if len_found_predictions != 0 else 0
    real_pass = real_ratio > LIVENESS_RATIO_THRESHOLD
    overall_pass = found_pass and real_pass



    cap.release()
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
        'overall_pass': overall_pass,
        'predictions': predictions

        }
    return res

def _predict_new_demo(frame, writer, REAL_THRESHOLD):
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

import os
def predict2_demo(path, REAL_THRESHOLD):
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
    
    blink_counter = 0
    real_counter = 0
    label = None

    predictions = []
    start_time = time.time()
    while True:  # infinite loop for webcam video capture

        ret, frame = cap.read()  # read a frame from the webcam

        if not ret:  # if a frame can't be read, exit the program
            print("Can't receive frame from camera/stream end")
            break

        #  # if the frame comes from webcam, flip it so it looks like a mirror.
        # if args.camera == 0:
        #     frame = cv2.flip(frame, 2)

        # start the tick counter for computing the processing time for each frame
        e1 = cv2.getTickCount()

        # frame = _predict(frame)
        # transform the BGR frame in grayscale
        prediction = _predict_new_demo(frame, writer, REAL_THRESHOLD)
        predictions.append(prediction)

    finish_time = time.time()
    


    found_predictions =  [p['pred'] for p in predictions if p['found']]
    len_predictions = len(predictions)
    len_found_predictions = len(found_predictions)
    found_ratio = len_found_predictions / len_predictions
    found_pass =  found_ratio > FACE_FOUND_RATIO_THRESHOLD
    real_ratio = math.fsum([p > REAL_THRESHOLD for p in found_predictions]) / len_found_predictions if len_found_predictions != 0 else 0
    real_pass = real_ratio > LIVENESS_RATIO_THRESHOLD
    overall_pass = found_pass and real_pass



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
        'overall_pass': overall_pass,
        'predictions': predictions
        }
    return res
