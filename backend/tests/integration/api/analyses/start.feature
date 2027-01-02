Feature: Start an analysis

  Scenario: Start with four good scans
    Given release 3 is in use
    And both workers are running
    And I have a case with four good scans
    When I press Start analysis
    Then the analysis has started with release 3
    And all four steps are waiting
    And there is one analysis, and one job in the outline queue

  Scenario: Come back later
    Given release 3 is in use
    And I have a case with four good scans
    When I press Start analysis
    And I open it again later
    Then the case shows the same analysis

  Scenario: The reply is lost, so I press Start again
    Given release 3 is in use
    And I have a case with four good scans
    When I press Start analysis
    And I press Start analysis
    Then I get the analysis that is already running
    And there is one analysis, and one job in the outline queue

  Scenario: Start in two tabs at the same moment
    Given release 3 is in use
    And I have a case with four good scans
    When I press Start analysis in two tabs at the same moment
    Then one tab starts the analysis and the other gets the same one
    And there is one analysis, and one job in the outline queue

  Scenario: A scan is missing
    Given release 3 is in use
    And I have a case with a T1 scan
    When I press Start analysis
    Then I am told "Add all four scans before you start."
    And the case is an untouched draft

  Scenario: Another tab removed a scan
    Given release 3 is in use
    And I have a case with four good scans
    And the T2 scan was removed in another tab
    When I press Start analysis
    Then I am told "Add all four scans before you start."
    And the case is an untouched draft

  Scenario: The scans don't belong together
    Given release 3 is in use
    And I have a case with the same scan in two rows
    When I press Start analysis
    Then I am told "These scans don't belong together. Check the notes beside them, then start again."
    And the case is an untouched draft

  Scenario: No models are in use
    Given I have a case with four good scans
    When I press Start analysis
    Then I am told "Analysis isn't available yet, because no models are in use. Your scans are saved."
    And the case is an untouched draft

  Scenario: Newer models come into use while the case waits
    Given release 3 is in use
    And I have a case with four good scans
    When I press Start analysis
    And release 4 comes into use
    And I open it again later
    Then the case still uses release 3

  Scenario Outline: Scans can't change once the analysis has started
    Given release 3 is in use
    And I have a case with four good scans
    When I press Start analysis
    And I <change> the T2 scan
    Then I am told "This case is already being analyzed, so its scans can't change."
    And the case keeps its four scans

    Examples:
      | change  |
      | replace |
      | remove  |

  Scenario: The server stops before everything is saved
    Given release 3 is in use
    And I have a case with four good scans
    When I press Start analysis and the server stops before the start is saved
    Then the case is an untouched draft
    And pressing Start analysis again works

  Scenario: The server stops after everything is saved
    Given release 3 is in use
    And I have a case with four good scans
    When I press Start analysis and the server stops after the start is saved
    And I press Start analysis
    Then I get the analysis that is already running
    And there is one analysis, and one job in the outline queue

  Scenario: The case was deleted in another tab
    Given release 3 is in use
    And I have a case with four good scans
    And the case was deleted in another tab
    When I press Start analysis
    Then I am told "We couldn't find this case. It may have been deleted."

  Scenario: The database can't be reached
    Given I have a case with four good scans
    And Postgres is down
    When I press Start analysis
    Then I am told "We couldn't start the analysis. Please try again."
