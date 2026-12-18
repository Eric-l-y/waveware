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
        p_term = self.kp * error
        derivative = (error - self._prev_error) / dt if dt > 0 else 0.0
        self._prev_error = error
        d_term = self.kd * derivative
        new_integral = self._integral + error * dt if dt > 0 else self._integral
        output = p_term + self.ki * new_integral + d_term
        # 抗积分饱和：输出超限时仅允许反向减小的积分更新，或钳位积分贡献
        if output > self.output_max:
            if self.ki * error < 0:
                self._integral = new_integral
            output = self.output_max
        elif output < self.output_min:
            if self.ki * error > 0:
                self._integral = new_integral
            output = self.output_min
        else:
            self._integral = new_integral
        return output

    def reset(self):
        self._integral = 0.0
        self._prev_error = 0.0

    def set_params(self, kp=None, ki=None, kd=None, setpoint=None, output_min=None, output_max=None):
        if kp is not None:
            self.kp = kp
        if ki is not None:
            self.ki = ki
        if kd is not None:
            self.kd = kd
        if setpoint is not None:
            self.setpoint = setpoint
        if output_min is not None:
            self.output_min = output_min
        if output_max is not None:
            self.output_max = output_max
