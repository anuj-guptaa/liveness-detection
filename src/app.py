from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect, Form
from fastapi.responses import StreamingResponse
from pydantic import condecimal
from websockets.exceptions import ConnectionClosed
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
import uvicorn
import asyncio
import cv2

import math
import time
import base64
import numpy as np
import json
import os
from pathlib import Path

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from tempfile import NamedTemporaryFile

from api import _predict, _predict_new, _predict_mediapipe_only, _predict_spoof_only, predict2, predict2_demo
from liveness_detection_util import predict

REAL_THRESHOLD = 0.7
LIVENESS_RATIO_THRESHOLD = 0.75
FACE_FOUND_RATIO_THRESHOLD = 0.25

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get('/')
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})
        
@app.post("/video/detect-faces")
def detect_faces(file: UploadFile = File(...)):
    
    temp = NamedTemporaryFile(delete=False)
    try:
        before_upload_time = time.perf_counter()
        try:
            contents = file.file.read()
            with temp as f:
                f.write(contents);
        except Exception:
            return {"message": "There was an error uploading the file"}
        finally:
            file.file.close()
        before_predict_time = time.perf_counter()
        res = predict2(temp.name)  # Pass temp.name to VideoCapture()
        after_predict_time = time.perf_counter()
        print(f"Upload Time: {before_predict_time - before_upload_time}")
        print(f"Predict Time: {after_predict_time - before_predict_time}")
    except Exception:
        return {"message": "There was an error processing the file"}
    finally:
        #temp.close()  # the `with` statement above takes care of closing the file
        os.remove(temp.name)
        
    return res


import sys
def iprint(*args, **kwargs):
    print(*args, **kwargs, file=sys.stderr)

def base64_to_image(base64_string):
    # Extract the base64 encoded binary data from the input string
    base64_data = base64_string.split(",")[1]
    # Decode the base64 data to bytes
    image_bytes = base64.b64decode(base64_data)
    # Convert the bytes to numpy array
    image_array = np.frombuffer(image_bytes, dtype=np.uint8)
    # Decode the numpy array as an image using OpenCV
    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
    return image

@app.websocket("/ws")
async def get_stream(websocket: WebSocket):

    start_inference_time = time.time()
    await websocket.accept()
    predictions = []
    start_time = None
    try:
        while True:
            received_text = await websocket.receive_text()
            received_dict = json.loads(received_text)
            # sometimes cannot convert to dict from locust testing
            # need to do another json.loads https://stackoverflow.com/a/69235222/13275449
            if isinstance(received_dict, str):
                received_dict = json.loads(received_dict)
            
            if received_dict['type'] == 'data':
            # video_binary = base64.b64decode(received_dict.replace("data:video/x-matroska;codecs=avc1;base64,", ""))
            # video_arr = np.frombuffer(video_binary, dtype=np.uint8)  
            # iprint(video_arr.shape)
                image = base64_to_image(received_dict['message'])
                prediction = _predict_new(image)
                predictions.append(prediction)
                iprint(prediction)
            elif received_dict['type'] == 'signal':
                if received_dict['message'] == 'START':
                    start_inference_time = time.time()
                    start_time = received_dict['jsTimestamp']
                elif received_dict['message'] == 'PAUSE':
                    found_predictions =  [p['pred'] for p in predictions if p['found']]
                    len_predictions = len(predictions)
                    len_found_predictions = len(found_predictions)
                    found_ratio = len_found_predictions / len_predictions
                    found_pass =  found_ratio > FACE_FOUND_RATIO_THRESHOLD
                    real_ratio = math.fsum([p > REAL_THRESHOLD for p in found_predictions]) / len_found_predictions if len_found_predictions != 0 else 0
                    real_pass = real_ratio > LIVENESS_RATIO_THRESHOLD
                    overall_pass = found_pass and real_pass
                    await websocket.send_json({'res': str(overall_pass), 'real_ratio': real_ratio, 'found_ratio': found_ratio,'start_time': start_time}) 
                    stop_inference_time = time.time()
                    total_inference_time = stop_inference_time - start_inference_time
                    iprint(f"{total_inference_time=}")
                    iprint(f"{len_predictions=}")
                    iprint(f"FPS={len_predictions/total_inference_time}")
                    predictions = []
                    start_time = None
                # else:
                #     iprint('INVALID')
    except (WebSocketDisconnect, ConnectionClosed):
        print("Client disconnected")   

# Allowed video MIME types and extensions
ALLOWED_VIDEO_MIME_TYPES = ["video/mp4", "video/mpeg", "video/x-msvideo", "video/quicktime", "video/webm"]
ALLOWED_VIDEO_EXTENSIONS = [".mp4", ".mpeg", ".avi", ".mov", ".webm"]


@app.post("/liveness-detection-demo")
def detect_faces_demo(
    file: UploadFile = File(...),
    confidence: condecimal(ge=0.0, le=1.0) = Form(0.5),
    ):
    # Create a temporary file to store the uploaded video
    temp = NamedTemporaryFile(delete=False)
    # temp_output = NamedTemporaryFile(suffix=".avi", delete=False)  # Create temp output file for video

    try:
        before_upload_time = time.perf_counter()
        try:
            contents = file.file.read()
            with temp as f:
                f.write(contents)
        except Exception:
            return {"message": "There was an error uploading the file"}
        finally:
            file.file.close()
            
        before_predict_time = time.perf_counter()
        res = predict(temp.name, confidence)  # Pass temp.name to VideoCapture()
        after_predict_time = time.perf_counter()
        print(f"Upload Time: {before_predict_time - before_upload_time}")
        print(f"Predict Time: {after_predict_time - before_predict_time}")
    except Exception:
        return {"message": "There was an error processing the file"}
    finally:
        #temp.close()  # the `with` statement above takes care of closing the file
        os.remove(temp.name)
        # os.remove(temp_output.name)

    return res

@app.get("/liveness-detection/fetch-processed-video")
async def get_video():
    video_path = Path("results/out.avi")

    if video_path.is_file():
        def iterfile():
            with open(video_path, mode="rb") as video_file:
                yield from video_file
        return StreamingResponse(iterfile(), media_type="video/avi", headers={"Content-Disposition": "attachment; filename=annotated_video"})
    else:
        raise HTTPException(status_code=404, detail="Video file not found.")


@app.post("/liveness-detection-test")
def livenss_detection_test(
        file: UploadFile = File(...),
        # confidence: condecimal(ge=0.0, le=1.0) = Form(0.9),
    ):
    
    # Create a temporary file to store the uploaded video
    temp = NamedTemporaryFile(delete=False)
    # temp_output = NamedTemporaryFile(suffix=".avi", delete=False)  # Create temp output file for video

    try:
        before_upload_time = time.perf_counter()
        try:
            contents = file.file.read()
            with temp as f:
                f.write(contents)
        except Exception as e:
            return {"message": "There was an error uploading the file"}
        finally:
            file.file.close()
            
        before_predict_time = time.perf_counter()
        # res = predict(temp.name, confidence)  # Pass temp.name to VideoCapture()
        res = predict(temp.name)  # Pass temp.name to VideoCapture()
        after_predict_time = time.perf_counter()
        print(f"Upload Time: {before_predict_time - before_upload_time}")
        print(f"Predict Time: {after_predict_time - before_predict_time}")
    except Exception as e:
        return {"message": "There was an error processing the file"}
    finally:
        #temp.close()  # the `with` statement above takes care of closing the file
        os.remove(temp.name)
        # os.remove(temp_output.name)

    return res