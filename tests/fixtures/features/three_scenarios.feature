Feature: Multi-scenario fixture for run-filter tests

  Scenario: Alpha scenario
    Given the prompt is:
      """
      Prompt for Alpha.
      """
    When I run the evaluation
    Then the response should contain "alpha"

  Scenario: Beta scenario
    Given the prompt is:
      """
      Prompt for Beta.
      """
    When I run the evaluation
    Then the response should contain "beta"

  Scenario: Gamma scenario
    Given the prompt is:
      """
      Prompt for Gamma.
      """
    When I run the evaluation
    Then the response should contain "gamma"
