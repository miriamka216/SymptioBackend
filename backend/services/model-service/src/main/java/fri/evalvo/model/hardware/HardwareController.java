package fri.evalvo.model.hardware;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Gives the client the CPU, RAM and disk of a device, 
 *  so the client can choose models that fit it. */
@RestController
public class HardwareController {

    private final HardwareService hardwareService;

    public HardwareController(HardwareService hardwareService) {
        this.hardwareService = hardwareService;
    }

    @GetMapping("/api/v1/hardware")
    public HardwareResponse hardware(@RequestParam("device_id") String deviceId) {
        return hardwareService.hardware(deviceId);
    }
}
