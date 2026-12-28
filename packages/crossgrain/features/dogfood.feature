Feature: Crossgrain runs its own workspace
  As a contributor I can use Crossgrain to inspect and check Crossgrain itself
  without recursively running the test suite from inside its own tests.

  Scenario: Discover the Crossgrain project
    Given the Crossgrain repository workspace
    When I validate the workspace
    Then validation succeeds and discovers the Crossgrain project

  Scenario: Plan the repository check
    Given the Crossgrain repository workspace
    When I plan the check task
    Then the plan includes repository policy, import boundaries, and project tests
    And the test task follows the import-boundary task

  Scenario: Inspect the project using JSON
    Given the Crossgrain repository workspace
    When I inspect project "crossgrain"
    Then its project root is "packages/crossgrain"

  Scenario: Select the project's test task
    Given the Crossgrain repository workspace
    When I select all project test tasks
    Then the selected tasks are "crossgrain-github:test, crossgrain:test"

  Scenario: Preview project documentation
    Given the Crossgrain repository workspace
    When I preview the existing project README
    Then the preview succeeds without modifying the README
