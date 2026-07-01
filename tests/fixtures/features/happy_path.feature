Feature: Refund policy check
  A happy-path scenario used by tests for discovery, list, and run.

  Scenario: Check refund tone
    Given the prompt is:
      """
      You are a helpful customer support agent. Explain the refund policy in a friendly tone.
      """
    When I run the evaluation
    Then the response should contain "refund"

  Scenario: Confirm policy accuracy
    Given the prompt is:
      """
      Summarize our return policy in one sentence.
      """
    When I run the evaluation
    Then the response should contain "return"
