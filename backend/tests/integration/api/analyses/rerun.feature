Feature: Rerun an analysis and open a previous one

  Background:
    Given release 3 is in use
    And I have a case with four good scans
    And I pressed Start analysis

  Scenario Outline: Rerun a case that <ended>
    Given the analysis <ended>
    When I open it again later
    Then I can rerun it
    When I press Rerun analysis
    Then a new analysis starts with release 3
    And it uses the same four scans as the first
    And I can't rerun it
    And no previous analysis is offered

    Examples:
      | ended         |
      | failed        |
      | was cancelled |

  Scenario: Rerun a finished case when another release is in use
    Given the analysis found a glioblastoma
    When release 4 comes into use
    And I open it again later
    Then I can rerun it
    When I press Rerun analysis
    Then a new analysis starts with release 4
    And it uses the same four scans as the first
    And the previous analyses are glioblastoma from release 3

  Scenario: The same models would only give the same result
    Given the analysis found a glioblastoma
    When I open it again later
    Then I can't rerun it
    When I press Rerun analysis
    Then I am told "This case already has a result from the models in use."
    And there is 1 analysis

  Scenario: No models are in use any more
    Given the analysis failed
    And no release is in use
    When I open it again later
    Then I can't rerun it
    When I press Rerun analysis
    Then I am told "Analysis isn't available yet, because no models are in use. Your scans are saved."
    And there is 1 analysis

  Scenario Outline: The rerun ends without a result
    Given the analysis found a glioblastoma
    And release 4 is in use
    And I pressed Rerun analysis
    And the analysis <ended>
    When I open it again later
    Then the case is <status>, and so is its row in the list
    And I can rerun it
    And the previous analyses are glioblastoma from release 3
    When I open the previous analysis
    Then it has its own steps, result and outline, from release 3

    Examples:
      | ended         | status    |
      | failed        | failed    |
      | was cancelled | cancelled |

  Scenario: Only analyses with a result are offered, newest first
    Given the analysis found a glioblastoma
    And release 4 is in use
    And I pressed Rerun analysis
    And the analysis failed
    And I pressed Rerun analysis
    And the analysis found an astrocytoma
    And release 5 is in use
    And I pressed Rerun analysis
    When I open it again later
    Then the previous analyses are astrocytoma from release 4, glioblastoma from release 3

  Scenario: The newest result is not a previous one
    Given the analysis found a glioblastoma
    When I open it again later
    Then no previous analysis is offered

  Scenario: Rerun in two tabs at the same moment
    Given the analysis found a glioblastoma
    And release 4 is in use
    When I press Rerun analysis in two tabs at the same moment
    Then one tab starts the rerun and the other gets the same one
    And there are 2 analyses
    And one job is waiting

  Scenario: The reply to Rerun is lost, so I press it again
    Given the analysis failed
    And I pressed Rerun analysis
    When I press Rerun analysis
    Then I get the same case back
    And there are 2 analyses

  Scenario: The database can't be reached
    Given the analysis found a glioblastoma
    And Postgres is down
    When I open the analysis by its address
    Then I am told "We couldn't open this analysis. Please try again."
