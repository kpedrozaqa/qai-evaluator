Feature: Per-scenario model targeting (FR-18a)

  Scenario: Targeted to anthropic provider
    Given the model under test is "anthropic:claude-placeholder"
    And the prompt is:
      """
      Greet the user briefly.
      """
    When I run the evaluation
    Then the response should contain "hello"
