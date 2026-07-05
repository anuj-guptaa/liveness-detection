from websockets.exceptions import ConnectionClosed
import websockets
import numpy as np
import asyncio
import cv2

from api import _predict

async def main():
    url = 'ws://liveness-detectifyiion.aibrainlab.co/ws'
    
    async for websocket in websockets.connect(url):
        try:
             #count = 1
             while True:
                contents = await websocket.recv()
                arr = np.frombuffer(contents, np.uint8)
                frame = cv2.imdecode(arr, cv2.IMREAD_UNCHANGED)
                prediction = _predict(frame)
                cv2.imshow('frame', frame)
                cv2.waitKey(1)
                #cv2.imwrite("frame%d.jpg" % count, frame)
                #count += 1
                await websocket.send(str(prediction))
        except ConnectionClosed:
            continue  # attempt reconnecting to the server (otherwise, call break)


asyncio.run(main())
