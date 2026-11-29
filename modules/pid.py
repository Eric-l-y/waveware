class PIDController:
    def __init__(self, kp, ki, kd, setpoint, output_min=0, output_max=10):
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.setpoint = setpoint
        self.output_min = output_min
        self.output_max = output_max
        self._integral = 0.0
        self._prev_error = 0.0

    def update(self, feedback, dt=1.0):
        error = self.setpoint - feedback
        self._integral += error * dt
        derivative = (error - self._prev_error) / dt if dt > 0 else 0
        self._prev_error = error
        output = self.kp * error + self.ki * self._integral + self.kd * derivative
        return max(self.output_min, min(self.output_max, output))

    def set_params(self, kp=None, ki=None, kd=None, setpoint=None):
        if kp is not None: self.kp = kp
        if ki is not None: self.ki = ki
        if kd is not None: self.kd = kd
        if setpoint is not None: self.setpoint = setpoint
