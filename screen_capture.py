"""
Screen capture module for the AI Screen Reader
"""
import pyautogui
import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
from typing import Optional, Tuple
import logging
from config import config

try:
    from window_capture import WindowCapture
    WINDOW_CAPTURE_AVAILABLE = True
except ImportError:
    WINDOW_CAPTURE_AVAILABLE = False

# Disable pyautogui failsafe for automation
pyautogui.FAILSAFE = False

class ScreenCapture:
    """Handles screen capture functionality"""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

        # Initialize window capture if available
        self.window_capture = None
        if WINDOW_CAPTURE_AVAILABLE:
            try:
                self.window_capture = WindowCapture()
                self.logger.info("Window capture initialized")
            except Exception as e:
                self.logger.warning(f"Failed to initialize window capture: {e}")

        # Capture mode: 'full_screen', 'browser', 'active_window'
        self.capture_mode = 'browser'  # Default to browser capture
        
    def capture_screen(self, region: Optional[Tuple[int, int, int, int]] = None) -> Optional[Image.Image]:
        """
        Capture screenshot of the screen or specified region

        Args:
            region: Tuple of (x, y, width, height) for custom region

        Returns:
            PIL Image object or None if capture fails
        """
        try:
            screenshot = None

            # Try browser capture first if window capture is available
            if self.capture_mode == 'browser' and self.window_capture:
                screenshot = self.window_capture.capture_browser_content()
                if screenshot:
                    self.logger.info(f"Browser content captured: {screenshot.size}")
                    return screenshot
                else:
                    self.logger.warning("Browser capture failed, falling back to full screen")

            # Fallback to traditional screen capture
            if region:
                # Capture specific region
                screenshot = pyautogui.screenshot(region=region)
            elif config.capture_region and not config.capture_full_screen:
                # Use configured region
                screenshot = pyautogui.screenshot(region=config.capture_region)
            else:
                # Capture full screen
                screenshot = pyautogui.screenshot()

            if screenshot:
                self.logger.info(f"Screenshot captured: {screenshot.size}")
            return screenshot

        except Exception as e:
            self.logger.error(f"Failed to capture screen: {e}")
            return None

    def set_capture_mode(self, mode: str):
        """Set capture mode: 'full_screen', 'browser', 'active_window'"""
        if mode in ['full_screen', 'browser', 'active_window']:
            self.capture_mode = mode
            self.logger.info(f"Capture mode set to: {mode}")
        else:
            self.logger.warning(f"Invalid capture mode: {mode}")

    def get_browser_windows(self):
        """Get list of available browser windows"""
        if self.window_capture:
            return self.window_capture.find_browser_windows()
        return []
    
    def preprocess_image(self, image: Image.Image) -> Image.Image:
        """
        Preprocess image for better OCR accuracy
        
        Args:
            image: PIL Image to preprocess
            
        Returns:
            Preprocessed PIL Image
        """
        try:
            # Convert to RGB first, then grayscale for better processing
            if image.mode != 'RGB':
                image = image.convert('RGB')

            # Convert to numpy array for OpenCV processing
            img_array = np.array(image)

            # Convert to grayscale
            gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)

            # Check if image is dark mode (dark background)
            mean_brightness = np.mean(gray)
            is_dark_mode = mean_brightness < 100

            if is_dark_mode:
                # For dark mode: invert, then process
                gray = cv2.bitwise_not(gray)

            # Apply CLAHE for better contrast
            clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8,8))
            enhanced = clahe.apply(gray)

            # Apply bilateral filter to reduce noise while preserving edges
            filtered = cv2.bilateralFilter(enhanced, 9, 75, 75)

            # Apply Otsu's thresholding
            _, thresh = cv2.threshold(filtered, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

            # Clean up with morphological operations
            kernel = np.ones((2, 2), np.uint8)
            cleaned = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
            cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel)

            # Convert back to PIL
            processed_image = Image.fromarray(cleaned)

            self.logger.debug(f"Image preprocessing completed (dark_mode: {is_dark_mode})")
            return processed_image
            
        except Exception as e:
            self.logger.error(f"Image preprocessing failed: {e}")
            return image  # Return original if preprocessing fails
    
    def resize_image(self, image: Image.Image, scale_factor: float = 2.0) -> Image.Image:
        """
        Resize image to improve OCR accuracy
        
        Args:
            image: PIL Image to resize
            scale_factor: Factor to scale the image by
            
        Returns:
            Resized PIL Image
        """
        try:
            new_size = (int(image.width * scale_factor), int(image.height * scale_factor))
            resized_image = image.resize(new_size, Image.Resampling.LANCZOS)
            self.logger.debug(f"Image resized from {image.size} to {new_size}")
            return resized_image
        except Exception as e:
            self.logger.error(f"Image resizing failed: {e}")
            return image
    
    def save_screenshot(self, image: Image.Image, filename: str) -> bool:
        """
        Save screenshot to file
        
        Args:
            image: PIL Image to save
            filename: Path to save the image
            
        Returns:
            True if successful, False otherwise
        """
        try:
            image.save(filename)
            self.logger.info(f"Screenshot saved to {filename}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to save screenshot: {e}")
            return False
    
    def get_screen_size(self) -> Tuple[int, int]:
        """
        Get screen dimensions
        
        Returns:
            Tuple of (width, height)
        """
        try:
            size = pyautogui.size()
            return size.width, size.height
        except Exception as e:
            self.logger.error(f"Failed to get screen size: {e}")
            return (1920, 1080)  # Default fallback
