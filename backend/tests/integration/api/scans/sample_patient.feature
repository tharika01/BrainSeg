Feature: Use the sample patient

  Scenario: Filling a blank case
    Given this computer has the sample's scans
    And I have a blank case
    When I press Use the sample patient
    Then all four rows hold the sample's scans, ready to use
    And the case is still a draft
    And the sample is no longer offered

  Scenario: The sample is offered only on a blank case
    Given this computer has the sample's scans
    When I press New case
    Then the sample is offered
    When I rename the case to "Class demo"
    Then the sample is no longer offered

  Scenario: A computer without the sample's scans
    Given I have a blank case
    When I press Use the sample patient
    Then I am told "The sample patient isn't available on this computer."
    And the sample is no longer offered
    And the case has no scans and no files

  Scenario: One of the sample's scans is damaged
    Given this computer has the sample's scans
    And one of them is damaged
    And I have a blank case
    When I press Use the sample patient
    Then I am told "The sample patient isn't available on this computer."
    And the case has no scans and no files

  Scenario: The case already has a scan
    Given this computer has the sample's scans
    And I have a case with a T1 scan
    When I press Use the sample patient
    Then I am told "This case has already been used. Create a new case to try the sample patient."
    And the earlier scan and its files are still there

  Scenario: I add a scan in another tab while the sample is being checked
    Given this computer has the sample's scans
    And I have a blank case
    When I press Use the sample patient, and add a T1 scan in another tab meanwhile
    Then I am told "This case has already been used. Create a new case to try the sample patient."
    And only the T1 scan from the other tab is kept

  Scenario: I delete the case in another tab while the sample is being checked
    Given this computer has the sample's scans
    And I have a blank case
    When I press Use the sample patient, and delete the case in another tab meanwhile
    Then I am told "We couldn't find this case. It may have been deleted."
    And the case has no scans and no files

  Scenario: The disk is full
    Given this computer has the sample's scans
    And I have a blank case
    And the disk is full
    When I press Use the sample patient
    Then I am told "We couldn't add the sample patient. Please try again."
    And the case has no scans and no files
    And the sample is offered

  Scenario: Postgres is down
    Given this computer has the sample's scans
    And I have a blank case
    And Postgres is down
    When I press Use the sample patient
    Then I am told "We couldn't add the sample patient. Please try again."

  Scenario: Replacing one of the sample's scans with my own
    Given this computer has the sample's scans
    And I have a case filled with the sample patient
    When I add a T1 scan
    Then the T1 scan is mine and the other three are the sample's
