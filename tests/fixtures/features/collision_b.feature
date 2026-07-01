Feature: Collision file B — same scenario name as collision_a (TC-044)

  Scenario: Check tone
    Given the prompt is:
      """
      Check tone from a different feature file.
      """
    When I run the evaluation
    Then the response should contain "friendly"
