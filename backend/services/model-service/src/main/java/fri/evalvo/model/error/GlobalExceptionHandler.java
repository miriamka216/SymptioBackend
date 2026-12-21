package fri.evalvo.model.error;

import fri.evalvo.model.error.ErrorResponse.InvalidField;
import fri.evalvo.model.error.ErrorResponse.ValidationDetails;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;

/** Catches exceptions and returns them as ErrorResponse with the right HTTP status. */
@RestControllerAdvice
public class GlobalExceptionHandler {

    @ExceptionHandler(DeviceNotFoundException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    public ErrorResponse handleDeviceNotFound(DeviceNotFoundException ex) {
        return new ErrorResponse("DEVICE_NOT_FOUND", ex.getMessage(), false);
    }

    @ExceptionHandler(DeviceUnavailableException.class)
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    public ErrorResponse handleDeviceUnavailable(DeviceUnavailableException ex) {
        return new ErrorResponse("DEVICE_UNAVAILABLE", ex.getMessage(), true);
    }

    @ExceptionHandler(MissingServletRequestParameterException.class)
    @ResponseStatus(HttpStatus.UNPROCESSABLE_CONTENT)
    public ErrorResponse handleMissingParam(MissingServletRequestParameterException ex) {
        var details = new ValidationDetails(List.of(new InvalidField(ex.getParameterName(), "This parameter is required.")));
        return new ErrorResponse("VALIDATION_ERROR", "The request has an invalid value.", details, false);
    }
}
