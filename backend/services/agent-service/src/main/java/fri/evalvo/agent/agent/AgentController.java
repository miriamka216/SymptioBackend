package fri.evalvo.agent.agent;

import fri.evalvo.agent.agent.AgentDtos.AgentPage;
import fri.evalvo.agent.agent.AgentDtos.AgentResponse;
import fri.evalvo.agent.agent.AgentDtos.CreateAgentRequest;
import fri.evalvo.agent.agent.AgentDtos.UpdateAgentRequest;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/** Public endpoints 53 to 56: saved agents with instructions and a default model. */
@RestController
@RequestMapping("/api/v1/agents")
public class AgentController {

    private final AgentService agentService;

    public AgentController(AgentService agentService) {
        this.agentService = agentService;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public AgentResponse create(@RequestBody CreateAgentRequest request) {
        return agentService.create(request);
    }

    @GetMapping
    public AgentPage list(@RequestParam(name = "limit", defaultValue = "20") int limit,
                          @RequestParam(name = "cursor", required = false) String cursor) {
        return agentService.list(limit, cursor);
    }

    @GetMapping("/{agentId}")
    public AgentResponse get(@PathVariable String agentId) {
        return agentService.get(agentId);
    }

    @PatchMapping("/{agentId}")
    public AgentResponse update(@PathVariable String agentId, @RequestBody UpdateAgentRequest request) {
        return agentService.update(agentId, request);
    }
}
