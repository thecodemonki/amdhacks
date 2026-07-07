import cv2
import numpy as np

class CourtCalibration:
    """
    Handles court calibration using a 4-point homography.
    Maps pixel coordinates from a broadcast-style camera view
    to real-world singles badminton court dimensions (6.1m x 13.4m).
    
    Corner mapping order:
      0: Top-Left (far-left court corner)   -> (0, 13.4)
      1: Top-Right (far-right court corner) -> (6.1, 13.4)
      2: Bottom-Left (near-left court corner) -> (0, 0)
      3: Bottom-Right (near-right court corner) -> (6.1, 0)
    """
    def __init__(self, pixel_corners):
        """
        Args:
            pixel_corners (list): List of 4 points [[x, y], ...] in pixel space.
        """
        if len(pixel_corners) != 4:
            raise ValueError("Pixel corners must contain exactly 4 points: [TL, TR, BL, BR]")

        self.pixel_corners = np.float32(pixel_corners)
        
        # Singles court dimensions: 6.1m wide, 13.4m long
        self.court_corners = np.float32([
            [0.0, 13.4],  # Top-Left
            [6.1, 13.4],  # Top-Right
            [0.0, 0.0],   # Bottom-Left
            [6.1, 0.0]    # Bottom-Right
        ])

        # Compute Homography matrices
        # H maps pixel -> court
        self.H = cv2.getPerspectiveTransform(self.pixel_corners, self.court_corners)
        # H_inv maps court -> pixel (useful for overlay rendering)
        self.H_inv = cv2.getPerspectiveTransform(self.court_corners, self.pixel_corners)

    def pixel_to_court(self, px, py):
        """
        Transforms a pixel coordinate (px, py) to real-world court coordinate (cx, cy) in meters.
        """
        # Manual matrix multiplication to avoid OpenCV reshaping overhead
        w = self.H[2, 0] * px + self.H[2, 1] * py + self.H[2, 2]
        if abs(w) < 1e-6:
            return 0.0, 0.0
        cx = (self.H[0, 0] * px + self.H[0, 1] * py + self.H[0, 2]) / w
        cy = (self.H[1, 0] * px + self.H[1, 1] * py + self.H[1, 2]) / w
        return round(float(cx), 3), round(float(cy), 3)

    def court_to_pixel(self, cx, cy):
        """
        Transforms a real-world court coordinate (cx, cy) back to pixel coordinate (px, py).
        """
        w = self.H_inv[2, 0] * cx + self.H_inv[2, 1] * cy + self.H_inv[2, 2]
        if abs(w) < 1e-6:
            return 0, 0
        px = (self.H_inv[0, 0] * cx + self.H_inv[0, 1] * cy + self.H_inv[0, 2]) / w
        py = (self.H_inv[1, 0] * cx + self.H_inv[1, 1] * cy + self.H_inv[1, 2]) / w
        return int(round(px)), int(round(py))

    def is_in_court(self, cx, cy, margin=1.0):
        """
        Checks if the court coordinate is within court boundaries (plus optional margin in meters).
        """
        return (-margin <= cx <= 6.1 + margin) and (-margin <= cy <= 13.4 + margin)

    def get_zone(self, cx, cy, player_type):
        """
        Determines the zone of the player: 'rearcourt', 'forecourt', or 'out'.
        
        For player_bottom:
          Rearcourt: y in [0, 3.35]
          Forecourt: y in [3.35, 6.7] (net is at 6.7)
        For player_top:
          Forecourt: y in [6.7, 10.05] (net is at 6.7)
          Rearcourt: y in [10.05, 13.4]
        """
        if not self.is_in_court(cx, cy):
            return "out"
            
        if player_type == "player_bottom":
            if 0 <= cy < 3.35:
                return "rearcourt"
            elif 3.35 <= cy <= 6.70:
                return "forecourt"
            else:
                return "out" # Crossed net
        elif player_type == "player_top":
            if 6.70 < cy <= 10.05:
                return "forecourt"
            elif 10.05 < cy <= 13.40:
                return "rearcourt"
            else:
                return "out" # Crossed net
        return "unknown"

    def get_side(self, cx):
        """
        Returns whether the coordinate is on the 'left' or 'right' side of the court.
        Midline is at x = 3.05.
        """
        if cx < 3.05:
            return "left"
        else:
            return "right"

if __name__ == "__main__":
    # Quick visual calibration test block
    # Standard corners for a 1920x1080 frame looking at a badminton court
    test_corners = [[500, 300], [1420, 300], [100, 900], [1820, 900]]
    cal = CourtCalibration(test_corners)
    
    # Test mapping
    px, py = 960, 600 # Center of screen
    cx, cy = cal.pixel_to_court(px, py)
    print(f"Pixel ({px}, {py}) -> Court ({cx}m, {cy}m)")
    
    px2, py2 = cal.court_to_pixel(cx, cy)
    print(f"Court ({cx}m, {cy}m) -> Pixel ({px2}, {py2})")
