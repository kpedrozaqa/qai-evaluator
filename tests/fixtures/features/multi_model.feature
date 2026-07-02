Feature: Multi-model comparison (FR-18a)
  A single scenario targeting two models runs one cell per model.

  Scenario: Compare providers
    Given the model under test is "anthropic:claude-opus-4-8"
    And the model under test is "openai:gpt-4o"
    And the prompt is:
      """
      Explain recursion in one sentence.
      """
    When I run the evaluation
    Then the response should contain "function"
