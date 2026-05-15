import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan, JointState
import math
import time
import cv2
import os

class ThreatTracker(Node):
    def __init__(self):
        super().__init__('threat_tracker')

        self.subscription = self.create_subscription(
            LaserScan,
            '/scan',
            self.scan_callback,
            10)
        
        self.joint_pub = self.create_publisher(JointState, '/ugv/joint_states', 10)
        
        self.threat_threshold = 0.1  
        self.cooldown_time = 0.0     
        
        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        os.makedirs("threat_photos", exist_ok=True)
        
        self.get_logger().info("Threat Tracker Active. Scanning environment...")

    def scan_callback(self, msg):
        if time.time() < self.cooldown_time:
            return

        ranges = msg.ranges
        valid_ranges = [r for r in ranges if r > 0.0]
        
        if not valid_ranges:
            return

        min_dist = min(valid_ranges)

        if min_dist < self.threat_threshold:
            min_index = ranges.index(min_dist)
            
            angle_rad = msg.angle_min + (min_index * msg.angle_increment)
            angle_deg = math.degrees(angle_rad)
            
            if angle_deg < 0:
                angle_deg += 360

            self.get_logger().info(f"Threat detected at {min_dist:.2f}m! Angle: {angle_deg:.1f} deg")
            self.engage_target(angle_deg)

    def engage_target(self, target_angle):

        mapped_angle_deg = target_angle - 270.0
        
        if mapped_angle_deg > 180.0:
            mapped_angle_deg -= 360.0
        elif mapped_angle_deg < -180.0:
            mapped_angle_deg += 360.0
            
        target_radians = -1.0 * math.radians(mapped_angle_deg)
-
        self.get_logger().info(f"Publishing to joint: {target_radians:.2f} rad")
        
        joint_msg = JointState()
        joint_msg.name = ['pt_base_link_to_pt_link1', 'pt_link1_to_pt_link2']
        joint_msg.position = [float(target_radians), 0.0] 
        self.joint_pub.publish(joint_msg)
     
        time.sleep(1.5) 

        for _ in range(5):
            self.cap.read()
            
        ret, frame = self.cap.read()
        if ret:

            direction = "unknown"
            if -45 <= mapped_angle_deg <= 45:
                direction = "front"
            elif 45 < mapped_angle_deg <= 135:
                direction = "left"
            elif mapped_angle_deg > 135 or mapped_angle_deg < -135:
                direction = "back"
            elif -135 <= mapped_angle_deg < -45:
                direction = "right"

            filename = f"threat_photos/{direction}_threat_{int(time.time())}.jpg"
            cv2.imwrite(filename, frame)
            self.get_logger().info(f"Visual captured: {filename}")
        else:
            self.get_logger().error("Failed to capture image from camera.")
        
        self.get_logger().info("Target acquired. Holding position...")
        time.sleep(1.0)
        

        self.get_logger().info("Resetting to center...")
        joint_msg.position = [0.0, 0.0]
        self.joint_pub.publish(joint_msg)
        
        self.cooldown_time = time.time() + 4.0

def main(args=None):
    rclpy.init(args=args)
    node = ThreatTracker()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.cap.release()
        node.destroy_node()
        rclpy.shutdown()

if name == '__main__':
    main()
