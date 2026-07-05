import time
import json
from locust import task
from locust_plugins.users.socketio import SocketIOUser

FPS = 1
EVERY = 0
FOR = 5

class MySocketIOUser(SocketIOUser):

    @task
    def my_task(self):
        self.my_value = None

        self.connect("wss://liveness.tokyo.cs.ait.ac.th/ws")

        # example of subscribe
        self.start_time = time.time()
        data_dict = {"type": "data", 
                    "message": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD/4gHYSUNDX1BST0ZJTEUAAQEAAAHIAAAAAAQwAABtbnRyUkdCIFhZWiAH4AABAAEAAAAAAABhY3NwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQAA9tYAAQAAAADTLQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAlkZXNjAAAA8AAAACRyWFlaAAABFAAAABRnWFlaAAABKAAAABRiWFlaAAABPAAAABR3dHB0AAABUAAAABRyVFJDAAABZAAAAChnVFJDAAABZAAAAChiVFJDAAABZAAAAChjcHJ0AAABjAAAADxtbHVjAAAAAAAAAAEAAAAMZW5VUwAAAAgAAAAcAHMAUgBHAEJYWVogAAAAAAAAb6IAADj1AAADkFhZWiAAAAAAAABimQAAt4UAABjaWFlaIAAAAAAAACSgAAAPhAAAts9YWVogAAAAAAAA9tYAAQAAAADTLXBhcmEAAAAAAAQAAAACZmYAAPKnAAANWQAAE9AAAApbAAAAAAAAAABtbHVjAAAAAAAAAAEAAAAMZW5VUwAAACAAAAAcAEcAbwBvAGcAbABlACAASQBuAGMALgAgADIAMAAxADb/2wBDAFA3PEY8MlBGQUZaVVBfeMiCeG5uePWvuZHI////////////////////////////////////////////////////2wBDAVVaWnhpeOuCguv/////////////////////////////////////////////////////////////////////////wAARCAEsAZADASIAAhEBAxEB/8QAGQABAQEBAQEAAAAAAAAAAAAAAAECAwQF/8QALBAAAgIBBAEDAwQDAQEAAAAAAAECESEDEjFRQSIyYRNxgQQzQpEjobFSYv/EABcBAQEBAQAAAAAAAAAAAAAAAAABAgP/xAAXEQEBAQEAAAAAAAAAAAAAAAAAAREx/9oADAMBAAIRAxEAPwD1AAAQCwowLJdAUCxYACwABAAAAAiFkvIGgSwBSABAAAACAUjBGwKBYAAAAQpAAAAAEAoAAAAAAAICgCAAAUAAAAOoACgAAEaKAIimXhmiAACiApAAAAhGaIwhQC4AAUABKBQBKFAAKM+TRPIChQAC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",
                    }
        TARGET_FRAME_SENT = FPS * FOR
        num_frame_sent = 0
        while True:
            self.start_time = time.time()
            self.send(json.dumps({"type": "signal", "message": "START", "jsTimestamp": str(time.time() * 1000)}), name="signal")
            while num_frame_sent <= TARGET_FRAME_SENT:
                data_dict["jsTimestamp"] = str(time.time() * 1000)
                self.send(json.dumps(data_dict), name="msg")
                time.sleep(1/FPS)
                num_frame_sent += 1
            self.send(json.dumps({"type": "signal", "message": "PAUSE", "jsTimestamp": str(time.time() * 1000)}), name="signal")
            num_frame_sent = 0
            time.sleep(EVERY)
        # # wait until I get a push message to on_message
        # while not self.my_value:
        #     time.sleep(0.1)

        # # wait for additional pushes, while occasionally sending heartbeats, like a real client would
        # self.sleep_with_heartbeat(10)

    def on_message(self, message):
        start_time = int(float(json.loads(message)['start_time'])) / 1000
        received_time = time.time()
        response_time = received_time - start_time
        print(f"{received_time} - {start_time} = {response_time}")
        # self.my_value = json.loads(message)["my_value"]
        self.environment.events.request.fire(
            request_type="WSS",
            name="msg",
            response_time=(response_time) * 1000,
            response_length=0,
            exception=None,
            context={}
        )

    if __name__ == "__main__":
        host = "https://liveness.tokyo.cs.ait.ac.th/"