Feature: Recover when a worker crashes or stops

  Background:
    Given release 3 is in use
    And I have a case with four good scans

  Scenario: No worker has ever run
    When I press Start analysis
    Then the analysis service isn't responding
    And the steps are waiting, waiting, waiting and waiting

  Scenario: The outline worker crashes, then comes back
    Given an outline worker is running
    And I pressed Start analysis
    When the worker is killed while its model runs
    And I open it again later
    Then the analysis service is responding, because that was just now
    When a minute passes
    And I open it again later
    Then the analysis service isn't responding
    And the steps are done, running, waiting and waiting
    When an outline worker starts
    And I open it again later
    Then the analysis service is responding

  Scenario: A step takes a very long time
    Given an outline worker is running
    And I pressed Start analysis
    When the model has been running for a minute
    And I open it again later
    Then the analysis service is responding
    And the steps are done, running, waiting and waiting

  Scenario: Many cases are ahead
    Given an outline worker is running
    And another case is being analyzed
    And I pressed Start analysis
    When the model has been running for a minute
    And I open it again later
    Then the analysis service is responding
    And the steps are waiting, waiting, waiting and waiting

  Scenario: Only the worker the case needs now matters
    Given I pressed Start analysis
    When only the type worker reports
    And I open it again later
    Then the analysis service isn't responding
    When the outline worker does its next job
    And I open it again later
    Then the analysis service is responding
    And the steps are done, done, waiting and waiting

  Scenario: The type worker is gone once the tumor is found
    Given I pressed Start analysis
    When the outline worker does its next job
    And only the outline worker reports
    And I open it again later
    Then the analysis service isn't responding
    And the page can say the outline is 6 ml

  Scenario: Cancel while no worker is there
    Given I pressed Start analysis
    When I cancel the analysis
    Then the case is cancelled
    And the analysis service is responding, because the case needs no worker

  Scenario Outline: The outline worker is killed
    Given I pressed Start analysis
    When the outline worker is killed <moment>
    And other workers do every job they can
    And the daily cleanup runs a day after the crash
    And I open it again later
    Then the steps are done, done, done and done
    And only the recorded outline and the four scans are kept

    Examples:
      | moment                              |
      | before the outline file is saved    |
      | after the outline file is saved     |
      | after the outline's record is saved |

  Scenario: The type worker is killed
    Given I pressed Start analysis
    When the outline worker does its next job
    And the type worker is killed while the model runs
    And other workers do every job they can
    And I open it again later
    Then the steps are done, done, done and done
    And no job is left

  Scenario: Every try ends in a crash
    Given I pressed Start analysis
    When the outline worker is killed while the model runs, 3 times
    And other workers do every job they can
    And I open it again later
    Then the case has failed
    And the steps are done, failed, skipped and skipped
    And no job is left

  Scenario: Two outline workers clear a queue together
    Given two outline workers are running
    And 5 more cases with four good scans
    When I press Start analysis on all of them
    Then every case is outlined once, and both workers helped
