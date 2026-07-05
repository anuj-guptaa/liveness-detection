var canvas1 = document.getElementById('c1');
var context1 = canvas1.getContext('2d');
const video = document.querySelector("#videoElement");

video.width = 400;
video.height = 300;



let ws = new WebSocket(((window.location.protocol === "https:") ? "wss://" : "ws://") + window.location.host + "/ws");


ws.onopen = () => {
    if (navigator.mediaDevices.getUserMedia) {
        navigator.mediaDevices.getUserMedia({
            video: true
        })
            .then(function (stream) {
                video.srcObject = stream;
                video.play();
                return new Promise(resolve => video.onplaying = resolve);
                // https://stackoverflow.com/a/36141523/13275449
            })
            .then(() => continuousHello())
            .catch(function (err0r) {
    
            });
    }
    
    
};


const FPS = 1
const EVERY = 0
const FOR = 5

document.getElementById('fps').innerHTML = FPS;
document.getElementById('infer_every').innerHTML = EVERY;
document.getElementById('infer_for').innerHTML = FOR;

// modified from https://stackoverflow.com/a/30428004/13275449
function timer(seconds, elementId) {
    var remaningTime = seconds;
    countdownTimeout = window.setTimeout(function() {
      document.getElementById(elementId).innerHTML = remaningTime
      console.log(remaningTime);
      if (remaningTime > 1) {
        timer(remaningTime - 1, elementId); 
      }
    }, 1000);

  }

  
function sendImageData() {
    width = video.width;
    height = video.height;
    context1.drawImage(video, 0, 0, width, height);
    var data = canvas1.toDataURL('image/jpeg', 0.1);
    // context1.clearRect(0, 0, width, height);
    // console.log(data)
    ws.send(JSON.stringify({type: "data", message: data, jsTimestamp: new Date().getTime()}));
    console.log('hi')

}

var startTime = new Date().getTime()

function continuousHello() {
    // Log "hello" continuously for 3 seconds
    startTime = new Date().getTime()
    timer(FOR-1, "sending_status_countdown")
    ws.send(JSON.stringify({type: "signal", message: "START", jsTimestamp: new Date().getTime()}))
    document.getElementById('sending_status').innerHTML = "SENDING";
    document.getElementById("sending_status").style.color = "green"
    
    var intervalID = setInterval(sendImageData, 1000/FPS); // Log every second
    
    // Pause for 5 seconds and then repeat the process
    setTimeout(function() {
        clearInterval(intervalID); // Stop logging "hello"
        finishTime = new Date().getTime()
        timer(EVERY-1, "sending_status_countdown")
        ws.send(JSON.stringify({type: "signal", message: "PAUSE", jsTimestamp: new Date().getTime()}))
        document.getElementById('sending_status').innerHTML = "PAUSE";
        document.getElementById("sending_status").style.color = "red"
        console.log(`Process for: ${finishTime - startTime}`)
        setTimeout(function() {
            continuousHello();
            newStartTime = new Date().getTime()
            console.log(`Pause for: ${newStartTime - finishTime}`)
            startTime = newStartTime
        }
            , EVERY*1000); // Repeat the whole process after 5 seconds
        // console.log()
    }, FOR*1000); // Pause after 3 seconds

}
ws.onmessage = (ev) => {
    data = JSON.parse(ev.data)
    document.getElementById('pred').innerHTML = data['res'];
    document.getElementById('real_ratio').innerHTML = data['real_ratio'].toFixed(2);
    document.getElementById('found_ratio').innerHTML = data['found_ratio'].toFixed(2);
    console.log(`received time: ${new Date().getTime()}`)
    console.log(`start time: ${data['start_time']}`)
    document.getElementById('total_time').innerHTML = (new Date().getTime() - data['start_time']) / 1000
    }

