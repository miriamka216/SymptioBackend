package fri.evalvo.model.hardware;

import fri.evalvo.model.client.RuntimeClient;
import fri.evalvo.model.error.DeviceNotFoundException;
import fri.evalvo.model.error.DeviceUnavailableException;
import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClientException;

/** Returns the hardware of a device from Runtime Service 
 *  or throws exception if Runtime Service fails. */
@Service
public class HardwareService {

    private final RuntimeClient runtimeClient;

    public HardwareService(RuntimeClient runtimeClient) {
        this.runtimeClient = runtimeClient;
    }

    public HardwareResponse hardware(String deviceId) {
        try {
            return runtimeClient.hardware(deviceId);
        } catch (HttpClientErrorException.NotFound e) {
            throw new DeviceNotFoundException(deviceId);
        } catch (RestClientException e) {
            // Runtime Service is down, too slow or returned 5xx
            throw new DeviceUnavailableException(deviceId);
        }
    }
}
