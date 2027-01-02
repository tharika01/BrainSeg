Feature: List my cases

  Scenario: Someone new has no cases
    When I look at my cases
    Then I see no cases
    And there are 0 pages

  Scenario: The newest case comes first
    Given I have 3 cases
    When I look at my cases
    Then I see 3 cases, the newest first

  Scenario: Cases are shown 10 to a page
    Given I have 23 cases
    When I look at every page
    Then the pages hold 10, 10 and 3
    And each case appears once

  Scenario: A page past the end
    Given I have 23 cases
    When I look at page 9
    Then I see no cases
    And there are 3 pages

  Scenario: Other people's cases stay private
    Given I have 1 case
    And someone else has 2 cases
    When I look at my cases
    Then I see 1 case, the newest first
