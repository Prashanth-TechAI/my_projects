import queue
import numpy as np
import sounddevice as sd

class Recorder:
    def __init__(self, threshold, sample_rate, debug=False):
        self.threshold     = threshold
        self.sample_rate   = sample_rate
        self.debug         = debug
        self.frame_len     = int(0.02 * sample_rate)
        self.buf           = []
        self.silence_frames= 0
        self.q             = queue.Queue()

        self.stream = sd.InputStream(
            samplerate=sample_rate,
            channels=1,
            dtype="float32",
            blocksize=self.frame_len,
            callback=self._callback,
        )

    def _callback(self, indata, frames, time, status):
        frame = indata[:,0]
        rms   = float(np.sqrt((frame**2).mean()))
        if self.debug:
            print(f"[VAD] rms={rms:.3f}")
        self.buf.append(frame.copy())
        if rms < self.threshold:
            self.silence_frames += 1
            if self.silence_frames * self.frame_len / self.sample_rate > 0.3:
                audio = np.concatenate(self.buf)
                self.buf, self.silence_frames = [], 0
                int16 = (audio * 32767).astype(np.int16)
                self.q.put(int16)
        else:
            self.silence_frames = 0

    def start(self):  self.stream.start()
    def stop(self):   self.stream.stop()
    def close(self):  self.stream.close()

def calibrate_noise(duration, sample_rate):
    import numpy as np
    data = sd.rec(int(duration*sample_rate), samplerate=sample_rate, channels=1)
    sd.wait()
    rms = float(np.sqrt((data.flatten()**2).mean()))
    return max(rms*0.5, 0.01)
