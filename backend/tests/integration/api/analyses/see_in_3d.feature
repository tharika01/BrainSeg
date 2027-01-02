Feature: See the scan and its outline in 3D

  Background:
    Given release 3 is in use
    And I have a case whose scans have a mark on the patient's left
    And I pressed Start analysis

  Scenario: The scan is there before the outline
    When I open it again later
    Then each of the four scans can be downloaded
    And there is no outline to show yet

  Scenario: The outline appears once the tumor is found
    When the outline worker outlines the mark
    And I open it again later
    Then the outline can be downloaded
    And the outline lies exactly on the mark, on the patient's left

  Scenario: The outline is asked for too early
    When I ask for the outline
    Then I am told "There is no outline for this analysis."

  Scenario: No tumor region is detected
    When the outline worker finds nothing to outline
    And I open it again later
    Then there is no outline to show yet
    And each of the four scans can be downloaded

  Scenario: The analysis is cancelled after the outline was made
    When the outline worker outlines the mark
    And the case became cancelled in another tab
    And I open it again later
    Then the outline can be downloaded
