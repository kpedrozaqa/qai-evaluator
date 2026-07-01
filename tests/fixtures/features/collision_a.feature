Feature: Collision file A — same scenario name as collision_b (TC-044)

  Scenario: Check tone
    Given the prompt is:
      """
      Check the tone of this response.
      """
    When I run the evaluation
    Then the response should contain "friendly"
