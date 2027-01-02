Feature: Scans that don't belong together

  Scenario: One scan doesn't line up with the others
    Given I have a case with a T1 scan
    And I added a T2 scan that lines up
    When I add a FLAIR scan that sits somewhere else
    Then the case says "FLAIR doesn't line up with your other scans. Use four from the same visit, prepared the same way."
    And all 3 scans are kept

  Scenario: Two scans don't line up, and either could be the wrong one
    Given I have a case with a T1 scan
    When I add a FLAIR scan that sits somewhere else
    Then the case says "T1 and FLAIR don't line up with each other. Use four from the same visit, prepared the same way."
    And all 2 scans are kept

  Scenario: The same scan in two rows, compressed differently
    Given I have a case with a T1 scan
    When I add the same scan as T2, compressed differently
    Then the case says "T1 and T2 are the same scan. Replace one of them."
    And all 2 scans are kept

  Scenario: Replacing the scan that didn't line up
    Given I have a case with a T1 scan
    And I added a FLAIR scan that sits somewhere else
    When I replace the FLAIR scan with one that lines up
    Then the case has no problems

  Scenario: Removing the scan that was there twice
    Given I have a case with a T1 scan
    And I added the same scan as T2, compressed differently
    When I remove the T2 scan
    Then the case has no problems
