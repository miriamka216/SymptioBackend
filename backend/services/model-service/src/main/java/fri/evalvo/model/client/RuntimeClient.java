package fri.evalvo.model.client;

import fri.evalvo.model.hardware.HardwareResponse;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

/** Internal endpoints of Runtime Service. 
 *  In the background, Spring creates a class for this interface that sends the requests. */
@HttpExchange("/internal/v1")
public interface RuntimeClient {

    /** Asks Runtime Service for the CPU, RAM and disk of the device. 
     *  Runtime Service reads them. */
    @GetExchange("/devices/{deviceId}/hardware")
    HardwareResponse hardware(@PathVariable String deviceId);
    
}
