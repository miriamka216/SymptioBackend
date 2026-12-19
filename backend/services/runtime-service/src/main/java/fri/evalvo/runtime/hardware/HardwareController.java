package fri.evalvo.runtime.hardware;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

/** Internal endpoint that gives Model Service the hardware of device. */
@RestController
public class HardwareController {

    private final HardwareService hardwareService;

    public HardwareController(HardwareService hardwareService) {
        this.hardwareService = hardwareService;
    }

    @GetMapping("/internal/v1/devices/{deviceId}/hardware")
    public HardwareResponse hardware(@PathVariable String deviceId) {
        return hardwareService.hardware(deviceId);
    }
}
