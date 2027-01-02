Feature: Change scans after a failed or cancelled analysis

  Background:
    Given release 3 is in use
    And I have a case with four good scans

  Scenario: Change the scans and start again
    Given my analysis failed
    When I choose Change scans
    Then the case is a draft with the same four scans
    When I replace the T2 scan
    And I press Start analysis
    Then a new analysis uses the scans in the case now

  Scenario: Change scans after cancelling
    Given my analysis found a tumor and I cancelled it
    When I choose Change scans
    Then the case is a draft with the same four scans
    And no outline is kept
    And the earlier analysis still knows which scans it used

  Scenario: The scan I replace is deleted
    Given my analysis found a tumor and I cancelled it
    When I choose Change scans
    And I replace the T2 scan
    Then only the files of the scans in the case are kept
    And the earlier analysis still knows which scans it used

  Scenario: The scan I remove is deleted
    Given my analysis found a tumor and I cancelled it
    When I choose Change scans
    And I take out the T2 scan
    Then only the files of the scans in the case are kept

  Scenario: A case that is being analyzed
    Given I pressed Start analysis
    When I choose Change scans
    Then I am told "This case is being analyzed. Cancel the analysis first, then change its scans."
    And the case is still analyzing

  Scenario: A case with a result
    Given my analysis gave a result
    When I choose Change scans
    Then I am told "This case already has a result. Create a new case to use different scans."
    And the case is still done

  Scenario: A case whose earlier analysis gave a result
    Given my analysis gave a result
    And release 4 is in use
    And my next analysis found a tumor and I cancelled it
    When I choose Change scans
    Then I am told "This case already has a result. Create a new case to use different scans."
    And the case is still cancelled
    When I replace the T2 scan
    Then I am told "This case has already been analyzed. Create a new case to use different scans."
    And the daily cleanup deletes nothing

  Scenario: Choose it twice, such as after a lost reply
    Given my analysis failed
    When I choose Change scans
    And I choose Change scans
    Then the case is a draft with the same four scans

  Scenario: The cancelled analysis is still being worked on
    Given I pressed Start analysis
    When the worker saves its outline at the moment I change the scans of the cancelled case
    Then the case is a draft with the same four scans
    And no outline is kept

  Scenario: The worker of the cancelled analysis comes back after I started again
    Given I pressed Start analysis
    When I cancel, change a scan and start again while the worker is busy
    Then a new analysis uses the scans in the case now
    And no outline is kept

  Scenario: Start just after Change scans, in another tab
    Given my analysis found a tumor and I cancelled it
    When I choose Change scans and, at the same moment, Start analysis
    Then a new analysis uses the scans in the case now
    And no outline is kept

  Scenario: Start just before Change scans, in another tab
    Given my analysis failed
    When I press Start analysis and, at the same moment, Change scans
    Then I am told "This case is being analyzed. Cancel the analysis first, then change its scans."
    And the case is still analyzing

  Scenario: Delete just after Change scans, in another tab
    Given my analysis found a tumor and I cancelled it
    When I choose Change scans and, at the same moment, Delete
    Then nothing about it is left

  Scenario: Delete just before Change scans, in another tab
    Given my analysis found a tumor and I cancelled it
    When I press Delete and, at the same moment, Change scans
    Then I am told "We couldn't find this case. It may have been deleted."
    And nothing about it is left

  Scenario: A scan is replaced just after Change scans, in another tab
    Given my analysis found a tumor and I cancelled it
    When I choose Change scans and, at the same moment, replace the T2 scan
    Then the case is a draft with the new T2 scan
    And only the files of the scans in the case are kept

  Scenario: A scan is replaced just before a second Change scans, in another tab
    Given my analysis found a tumor and I cancelled it
    And I chose Change scans
    When I replace the T2 scan and, at the same moment, choose Change scans
    Then the case is a draft with the new T2 scan
    And only the files of the scans in the case are kept

  Scenario: The outline can't be deleted at once
    Given my analysis found a tumor and I cancelled it
    And its files can't be deleted for now
    When I choose Change scans
    Then the case is a draft with the same four scans
    And the daily cleanup deletes the outline and nothing else

  Scenario: The case was deleted in another tab
    Given my analysis failed
    When I delete the case
    And I choose Change scans
    Then I am told "We couldn't find this case. It may have been deleted."

  Scenario: The database can't be reached
    Given Postgres is down
    When I choose Change scans
    Then I am told "We couldn't make this case a draft again. Please try again."
