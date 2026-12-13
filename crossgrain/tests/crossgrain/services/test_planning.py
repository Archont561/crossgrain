from crossgrain.services.planning import PlanningService
from crossgrain.services.workspace import Workspace


def test_plan_selected_is_prerequisite_first_and_deduplicates(tmp_path):
    (tmp_path / "crossgrain.toml").write_text("""[workspace]
projects=[]
[tasks.base]
command="echo base"
[tasks.left]
command="echo left"
depends=["base"]
[tasks.right]
command="echo right"
depends=["base"]
""")
    plan = PlanningService(Workspace(tmp_path)).plan_selected(["left", "right"])
    assert plan.selected == ("left", "right")
    assert plan.order.count("base") == 1
    assert plan.order.index("base") < plan.order.index("left")
    assert plan.order.index("base") < plan.order.index("right")
