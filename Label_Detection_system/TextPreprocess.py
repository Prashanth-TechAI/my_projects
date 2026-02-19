import cv2
import numpy as np
import logging
import time
from concurrent.futures import ThreadPoolExecutor
import multiprocessing

logger = logging.getLogger()

class SmartTextEnhancer:
    def __init__(self, denoise_retries: int = 0, max_workers: int = 2):
        self.denoise_retries = max(0, int(denoise_retries))
        self.max_workers = min(max_workers, multiprocessing.cpu_count())

    def enhance_text(self, img_input):
        t0 = time.perf_counter()
        try:
            img = self._load(img_input)
            
            if self._is_high_quality(img):
                logger.info("enhance_text: high quality detected, minimal processing")
                return self._minimal_enhancement(img)
            
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                upscale_future = executor.submit(self._upscale, img)
                up = upscale_future.result()
                denoise_future = executor.submit(self._denoise_fast, up)
                dn = denoise_future.result()
                sharpen_future = executor.submit(self._sharpen_fast, dn)
                sh = sharpen_future.result()

            rgb = cv2.cvtColor(sh, cv2.COLOR_GRAY2RGB)
            
            elapsed = time.perf_counter() - t0
            logger.info(f"enhance_text: completed in {elapsed:.2f}s")
            return rgb
            
        except Exception as e:
            logger.exception("enhance_text: failed: %s", str(e))
            return self._minimal_enhancement(img_input)

    def _is_high_quality(self, img):
        if min(img.shape[:2]) > 800:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img
            laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
            return laplacian_var > 100
        return False

    def _minimal_enhancement(self, img):
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img
        
        enhanced = cv2.addWeighted(gray, 1.2, cv2.GaussianBlur(gray, (0, 0), 1.0), -0.2, 0)
        return cv2.cvtColor(enhanced, cv2.COLOR_GRAY2RGB)

    def _upscale(self, img):
        try:
            h, w = img.shape[:2]
            
            if min(h, w) > 600:
                return img
                
            min_dim = min(h, w)
            if min_dim < 300:
                sf = 2.0
            elif min_dim < 500:
                sf = 1.5
            else:
                sf = 1.0
                
            if sf > 1.0:
                new_w, new_h = int(w * sf), int(h * sf)
                img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
                
            return img
        except Exception as e:
            logger.warning("_upscale failed: %s", str(e))
            return img

    def _denoise_fast(self, img):
        """Faster denoising with reduced parameters"""
        try:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img
            
            denoised = cv2.fastNlMeansDenoising(
                gray, 
                h=4,
                templateWindowSize=5,
                searchWindowSize=15
            )
            
            return denoised
            
        except Exception as e:
            logger.warning("_denoise_fast failed: %s", str(e))
            return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img

    def _sharpen_fast(self, img):
        try:
            gray = img if len(img.shape) == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            gaussian = cv2.GaussianBlur(gray, (0, 0), 1.0)
            sharpened = cv2.addWeighted(gray, 1.5, gaussian, -0.5, 0)
            
            return sharpened
            
        except Exception as e:
            logger.warning("_sharpen_fast failed: %s", str(e))
            return img

    def _load(self, i):
        if isinstance(i, str):
            img = cv2.imread(i)
            if img is None:
                raise FileNotFoundError(f"Cannot read image at {i!r}")
            return img
        if i is None or not isinstance(i, np.ndarray) or i.size == 0:
            raise ValueError("Invalid image input: expected non-empty numpy array or path string")
        return i.copy()