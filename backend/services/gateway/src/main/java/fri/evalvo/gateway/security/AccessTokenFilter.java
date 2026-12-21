package fri.evalvo.gateway.security;

import fri.evalvo.gateway.error.ErrorResponse;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import tools.jackson.databind.json.JsonMapper;

/** Lets a request through only if the Authorization header has the right token. Health checks need no token. */
@Component
public class AccessTokenFilter extends OncePerRequestFilter {

    private final String expectedHeader;
    private final JsonMapper jsonMapper;

    public AccessTokenFilter(@Value("${evalvo.access-token}") String accessToken, JsonMapper jsonMapper) {
        this.expectedHeader = "Bearer " + accessToken;
        this.jsonMapper = jsonMapper;
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        return request.getRequestURI().startsWith("/actuator/");
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain) throws ServletException, IOException {
        if (expectedHeader.equals(request.getHeader(HttpHeaders.AUTHORIZATION))) {
            chain.doFilter(request, response);
            return;
        }
        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding("UTF-8");
        jsonMapper.writeValue(response.getWriter(), new ErrorResponse("UNAUTHORIZED", "The access token is missing or not valid.", false));
    }
}
