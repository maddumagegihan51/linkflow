import bpy
from bpy.props import (
    BoolProperty,
    IntProperty,
    StringProperty,
    EnumProperty,
    PointerProperty,
)


class LinkFlowSettings(bpy.types.PropertyGroup):
    search_filter: StringProperty(
        name="Search",
        description="Filter libraries by name, path, or object/collection name",
        default="",
    )

    sort_by: EnumProperty(
        name="Sort By",
        items=[
            ('NAME', "Name", "Sort by library name"),
            ('STATUS', "Status", "Sort by health status"),
            ('PATH', "Path", "Sort by file path"),
            ('USERS', "Users", "Sort by number of users"),
            ('OVERRIDES', "Overrides", "Sort by override count"),
        ],
        default='NAME',
    )

    sort_reverse: BoolProperty(
        name="Reverse Sort",
        default=False,
    )

    filter_status: EnumProperty(
        name="Status Filter",
        items=[
            ('ALL', "All", "Show all libraries"),
            ('HEALTHY', "Healthy", "Show only healthy libraries"),
            ('MISSING', "Missing", "Show only missing libraries"),
            ('BROKEN', "Broken", "Show only broken libraries"),
        ],
        default='ALL',
    )

    filter_path_type: EnumProperty(
        name="Path Type",
        items=[
            ('ALL', "All", "Show all path types"),
            ('RELATIVE', "Relative", "Show only relative paths"),
            ('ABSOLUTE', "Absolute", "Show only absolute paths"),
        ],
        default='ALL',
    )

    filter_library_type: EnumProperty(
        name="Library Type",
        items=[
            ('ALL', "All", "Show all library types"),
            ('LINKED', "Linked", "Show only linked libraries"),
            ('OVERRIDE', "Override", "Show only libraries with overrides"),
        ],
        default='ALL',
    )

    show_favorites_only: BoolProperty(
        name="Favorites Only",
        description="Only show favorite libraries",
        default=False,
    )

    selected_library_index: IntProperty(
        name="Selected Library",
        default=-1,
        min=-1,
    )

    library_list_version: IntProperty(
        name="List Version",
        description="Incremented when list needs refresh",
        default=0,
    )

    health_report_text: StringProperty(
        name="Health Report",
        default="",
    )

    dashboard_mode: EnumProperty(
        name="Dashboard Mode",
        items=[
            ('LIBRARIES', "Libraries", "Library list view"),
            ('DETAILS', "Details", "Library details view"),
            ('HEALTH', "Health", "Health dashboard"),
            ('STATS', "Statistics", "Scene statistics"),
            ('OVERRIDES', "Overrides", "Override management"),
            ('REPORTS', "Reports", "Report generation"),
        ],
        default='LIBRARIES',
    )


classes = (
    LinkFlowSettings,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.linkflow = PointerProperty(type=LinkFlowSettings)


def unregister():
    del bpy.types.Scene.linkflow
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
