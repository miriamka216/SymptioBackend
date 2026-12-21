package fri.evalvo.agent.error;

import fri.evalvo.agent.error.ErrorResponse.InvalidField;
import fri.evalvo.agent.error.ErrorResponse.ValidationDetails;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

/** Catches exceptions and returns them as ErrorResponse with the right HTTP status. */
@RestControllerAdvice
public class GlobalExceptionHandler {

    @ExceptionHandler(AgentNotFoundException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    public ErrorResponse handleAgentNotFound(AgentNotFoundException ex) {
        return new ErrorResponse("AGENT_NOT_FOUND", ex.getMessage(), false);
    }

    @ExceptionHandler(InvalidAgentException.class)
    @ResponseStatus(HttpStatus.UNPROCESSABLE_CONTENT)
    public ErrorResponse handleInvalidAgent(InvalidAgentException ex) {
        return new ErrorResponse("INVALID_AGENT", ex.getMessage(), new ValidationDetails(ex.fields()), false);
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    @ResponseStatus(HttpStatus.UNPROCESSABLE_CONTENT)
    public ErrorResponse handleUnreadableBody(HttpMessageNotReadableException ex) {
        var details = new ValidationDetails(List.of(new InvalidField("body", "The body must be valid JSON.")));
        return new ErrorResponse("INVALID_AGENT", "The agent has an invalid value.", details, false);
    }

    @ExceptionHandler(InvalidQueryException.class)
    @ResponseStatus(HttpStatus.UNPROCESSABLE_CONTENT)
    public ErrorResponse handleInvalidQuery(InvalidQueryException ex) {
        var details = new ValidationDetails(List.of(new InvalidField(ex.field(), ex.getMessage())));
        return new ErrorResponse("INVALID_QUERY", "The query has an invalid value.", details, false);
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    @ResponseStatus(HttpStatus.UNPROCESSABLE_CONTENT)
    public ErrorResponse handleTypeMismatch(MethodArgumentTypeMismatchException ex) {
        var details = new ValidationDetails(List.of(new InvalidField(ex.getName(), "The value has a wrong type.")));
        return new ErrorResponse("INVALID_QUERY", "The query has an invalid value.", details, false);
    }
}
