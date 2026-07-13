import bpy
from bpy.props import BoolProperty, IntProperty, EnumProperty, StringProperty


_EVENT_TYPES = [
    ('DOUBLE_CLICK', "Double Click", "Double click to activate"),
    ('PRESS', "Press", "Single press to activate"),
    ('RELEASE', "Release", "Release to activate"),
    ('CLICK', "Click", "Click to activate"),
]


def _update_keymap(self, context):
    addon_kc = context.window_manager.keyconfigs.addon
    if not addon_kc:
        return
    km = addon_kc.keymaps.get("Window")
    if not km:
        return
    for kmi in km.keymap_items:
        if kmi.idname == "wm.call_menu_pie" and kmi.properties.name == "OBJECT_MT_LinkFlow_pie":
            kmi.type = self.pie_menu_key
            kmi.value = self.pie_menu_event
            break


class LinkFlowPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    autosave_before_open: BoolProperty(
        name="Auto-Save Before Opening Library",
        description="Automatically save current file before opening a linked library",
        default=True,
    )

    max_recent_libraries: IntProperty(
        name="Recent Libraries",
        description="Maximum number of recent libraries to track",
        default=15,
        min=1,
        max=50,
    )

    health_check_on_startup: BoolProperty(
        name="Health Check on Startup",
        description="Automatically run a library health check when opening a blend file",
        default=False,
    )

    default_report_format: EnumProperty(
        name="Default Report Format",
        description="Default format for generated reports",
        items=[
            ('TEXT', "Text", "Generate text reports"),
            ('CSV', "CSV", "Generate CSV reports"),
        ],
        default='TEXT',
    )

    pie_menu_key: StringProperty(
        name="Pie Menu Key",
        description="Key to activate the LinkFlow pie menu",
        default="L",
        update=_update_keymap,
    )

    pie_menu_event: EnumProperty(
        name="Pie Menu Trigger",
        description="How the key triggers the pie menu",
        items=_EVENT_TYPES,
        default='DOUBLE_CLICK',
        update=_update_keymap,
    )

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "autosave_before_open")
        layout.prop(self, "max_recent_libraries")
        layout.prop(self, "health_check_on_startup")
        layout.prop(self, "default_report_format")

        layout.separator()
        box = layout.box()
        box.label(text="Pie Menu Hotkey", icon='KEYINGSET')
        row = box.row(align=True)
        row.prop(self, "pie_menu_key", text="Key")
        row.prop(self, "pie_menu_event", text="Trigger")


classes = (LinkFlowPreferences,)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
