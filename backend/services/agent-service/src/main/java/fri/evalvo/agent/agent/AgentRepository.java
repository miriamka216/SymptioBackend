package fri.evalvo.agent.agent;

import java.util.List;
import org.springframework.data.domain.Limit;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AgentRepository extends JpaRepository<Agent, String> {

    /** First page of agents, ordered by agent_id. */
    List<Agent> findAllByOrderByAgentIdAsc(Limit limit);

    /** Next page: agents after the cursor. */
    List<Agent> findByAgentIdGreaterThanOrderByAgentIdAsc(String cursor, Limit limit);
}
