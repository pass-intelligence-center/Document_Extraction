import time
from pathlib import Path



class WaitService(): 
    
    
    @staticmethod
    def time_out(timeout_seconds: float):
    
        time.sleep(timeout_seconds)