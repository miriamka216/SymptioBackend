package fri.evalvo.agent.agent;

import fri.evalvo.agent.agent.AgentDtos.AgentPage;
import fri.evalvo.agent.agent.AgentDtos.AgentResponse;
import fri.evalvo.agent.agent.AgentDtos.AgentSummary;
import fri.evalvo.agent.agent.AgentDtos.CreateAgentRequest;
import fri.evalvo.agent.agent.AgentDtos.UpdateAgentRequest;
import fri.evalvo.agent.error.AgentNotFoundException;
import fri.evalvo.agent.error.ErrorResponse.InvalidField;
import fri.evalvo.agent.error.InvalidAgentException;
import fri.evalvo.agent.error.InvalidQueryException;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.springframework.data.domain.Limit;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Creates, lists, reads and updates agent profiles (FR-034). */
@Service
public class AgentService {

    static final int MAX_NAME_LENGTH = 200;
    static final int MAX_INSTRUCTIONS_LENGTH = 20_000;

    private final AgentRepository agentRepository;

    public AgentService(AgentRepository agentRepository) {
        this.agentRepository = agentRepository;
    }

    @Transactional
    public AgentResponse create(CreateAgentRequest request) {
        List<InvalidField> errors = new ArrayList<>();
        checkText(errors, "name", request.name(), MAX_NAME_LENGTH);
        checkText(errors, "model_id", request.modelId(), MAX_NAME_LENGTH);
        checkText(errors, "instructions", request.instructions(), MAX_INSTRUCTIONS_LENGTH);
        if (!errors.isEmpty()) {
            throw new InvalidAgentException(errors);
        }
        // TODO: check model_id in Model Service (404 MODEL_NOT_FOUND) once GET /api/v1/models/{model_id} exists.
        String agentId = "agent_" + UUID.randomUUID();
        Agent agent = new Agent(agentId, request.name().strip(), request.modelId().strip(), request.instructions().strip(), now());
        return AgentResponse.of(agentRepository.save(agent));
    }

    @Transactional(readOnly = true)
    public AgentPage list(int limit, String cursor) {
        if (limit < 1 || limit > 100) {
            throw new InvalidQueryException("limit", "The value must be between 1 and 100.");
        }
        // Read one more agent than asked, to know if there is a next page.
        Limit fetch = Limit.of(limit + 1);
        List<Agent> agents = cursor == null || cursor.isBlank()
                ? agentRepository.findAllByOrderByAgentIdAsc(fetch)
                : agentRepository.findByAgentIdGreaterThanOrderByAgentIdAsc(cursor, fetch);

        boolean hasNext = agents.size() > limit;
        List<Agent> page = hasNext ? agents.subList(0, limit) : agents;
        String nextCursor = hasNext ? page.getLast().getAgentId() : null;
        return new AgentPage(page.stream().map(AgentSummary::of).toList(), nextCursor);
    }

    @Transactional(readOnly = true)
    public AgentResponse get(String agentId) {
        return AgentResponse.of(find(agentId));
    }

    @Transactional
    public AgentResponse update(String agentId, UpdateAgentRequest request) {
        Agent agent = find(agentId);
        List<InvalidField> errors = new ArrayList<>();
        if (request.name() != null) checkText(errors, "name", request.name(), MAX_NAME_LENGTH);
        if (request.modelId() != null) checkText(errors, "model_id", request.modelId(), MAX_NAME_LENGTH);
        if (request.instructions() != null) checkText(errors, "instructions", request.instructions(), MAX_INSTRUCTIONS_LENGTH);
        if (request.name() == null && request.modelId() == null && request.instructions() == null) {
            errors.add(new InvalidField("body", "Send at least one of name, model_id or instructions."));
        }
        if (!errors.isEmpty()) {
            throw new InvalidAgentException(errors);
        }
        if (request.name() != null) agent.setName(request.name().strip());
        if (request.modelId() != null) agent.setModelId(request.modelId().strip());
        if (request.instructions() != null) agent.setInstructions(request.instructions().strip());
        agent.setUpdatedAt(now());
        return AgentResponse.of(agent);
    }

    private Agent find(String agentId) {
        return agentRepository.findById(agentId).orElseThrow(() -> new AgentNotFoundException(agentId));
    }

    private static void checkText(List<InvalidField> errors, String field, String value, int maxLength) {
        if (value == null || value.isBlank()) {
            errors.add(new InvalidField(field, "The value must not be empty."));
        } else if (value.strip().length() > maxLength) {
            errors.add(new InvalidField(field, "The value can have at most " + maxLength + " characters."));
        }
    }

    private static Instant now() {
        return Instant.now().truncatedTo(ChronoUnit.SECONDS);  // UTC without milliseconds
    }
}
