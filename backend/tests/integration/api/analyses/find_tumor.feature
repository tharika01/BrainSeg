Feature: Find the tumor

  Background:
    Given release 3 is in use
    And I have a case with four good scans
    And I pressed Start analysis

  Scenario: A tumor is found
    When the outline worker does its next job
    And I open it again later
    Then the steps are done, done, waiting and waiting
    And the page can say the outline is 6 ml
    And the outline covers the same grid as the scans
    And the type worker has one job waiting

  Scenario: I watch while the model runs
    When the outline worker does its next job and I look at the case meanwhile
    Then the steps were done, running, waiting and waiting

  Scenario: No tumor region is detected
    Given the model outlines nothing
    When the outline worker does its next job
    And I open it again later
    Then the case is done, with no tumor region detected
    And the steps are done, done, skipped and done
    And no job is left
    And no outline is kept

  Scenario Outline: A scan file can't be used
    Given the T2 file is <problem>
    When the outline worker does its next job
    And I open it again later
    Then the case has failed
    And the steps are failed, skipped, skipped and skipped
    And no job is left

    Examples:
      | problem                 |
      | missing                 |
      | cut off                 |
      | replaced by another one |

  Scenario: The model fails once, then works
    Given the model fails 1 time
    When the outline worker does every job it can
    And I open it again later
    Then the steps are done, done, waiting and waiting

  Scenario: The model fails on every try
    Given the model fails 3 times
    When the outline worker does every job it can
    And I open it again later
    Then the case has failed
    And the steps are done, failed, skipped and skipped
    And no job is left

  Scenario: The daily cleanup
    When the outline worker does its next job
    And another outline is left behind without a record
    And the daily cleanup runs a day later
    Then only the recorded outline and the four scans are kept

  Scenario: Delete a case that has an outline
    When the outline worker does its next job
    And I cancel the analysis
    And I delete the case
    Then nothing about it is left
