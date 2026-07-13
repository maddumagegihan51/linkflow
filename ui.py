import bpy
import os
from . import utils


# ===========================================================================
# STATUS ICON HELPERS
# ===========================================================================

def status_icon(status):
    return {
        'HEALTHY': 'CHECKBOX_HLT',
        'MISSING': 'ERROR',
        'BROKEN': 'CANCEL',
    }.get(status, 'QUESTION')


def path_type_icon(is_absolute):
    return 'LONGDISPLAY' if is_absolute else 'SHORTDISPLAY'


def favorite_icon(is_fav):
    return 'SOLO_ON' if is_fav else 'SOLO_OFF'


def pinned_icon(is_pinned):
    return 'PINNED' if is_pinned else 'UNPINNED'


# ===========================================================================
# MAIN DASHBOARD PANEL
# ===========================================================================

class VIEW3D_PT_LinkFlow(bpy.types.Panel):
    bl_label = "LinkFlow"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "LinkFlow"
    bl_order = 0

    def draw(self, context):
        layout = self.layout
        settings = context.scene.linkflow

        row = layout.row(align=True)
        row.scale_x = 1.0
        row.scale_y = 1.2

        modes = [
            ('LIBRARIES', "Libraries", 'LINK_BLEND'),
            ('DETAILS', "Details", 'INFO'),
            ('HEALTH', "Health", 'HEART'),
            ('STATS', "Stats", 'SHADERFX'),
            ('OVERRIDES', "Overrides", 'DECORATE_LIBRARY_OVERRIDE'),
            ('REPORTS', "Reports", 'TEXT'),
        ]
        for mode, label, icon in modes:
            props = row.operator("linkflow.set_dashboard_mode", text=label, icon=icon, depress=settings.dashboard_mode == mode)
            props.mode = mode

        layout.separator()

        if settings.dashboard_mode == 'LIBRARIES':
            draw_library_list(context, layout)
        elif settings.dashboard_mode == 'DETAILS':
            draw_details_view(context, layout)
        elif settings.dashboard_mode == 'HEALTH':
            draw_health_dashboard(context, layout)
        elif settings.dashboard_mode == 'STATS':
            draw_statistics_view(context, layout)
        elif settings.dashboard_mode == 'OVERRIDES':
            draw_overrides_view(context, layout)
        elif settings.dashboard_mode == 'REPORTS':
            draw_reports_view(context, layout)


# ===========================================================================
# LIBRARY LIST VIEW
# ===========================================================================

def draw_library_list(context, layout):
    settings = context.scene.linkflow

    row = layout.row(align=True)
    row.prop(settings, "search_filter", text="", icon='VIEWZOOM')
    row.operator("linkflow.refresh_list", text="", icon='FILE_REFRESH')

    row = layout.row(align=True)
    row.prop(settings, "sort_by", text="")
    if settings.sort_by == 'NAME':
        row.prop(settings, "sort_reverse", text="", icon='SORT_ASC' if not settings.sort_reverse else 'SORT_DESC')
    else:
        row.prop(settings, "sort_reverse", text="", icon='SORT_ASC' if not settings.sort_reverse else 'SORT_DESC')

    row = layout.row(align=True)
    row.prop(settings, "filter_status", text="")
    row.prop(settings, "filter_path_type", text="")
    row.prop(settings, "show_favorites_only", text="", icon='SOLO_ON')

    libs = _get_filtered_libraries(context)

    if not libs:
        layout.label(text="No libraries found", icon='INFO')
        return

    all_libs = list(bpy.data.libraries)
    box = layout.box()
    for lib in libs:
        lib_idx = all_libs.index(lib) if lib in all_libs else -1
        draw_library_row(box, context, lib, lib_idx)


def draw_library_row(box, context, lib, lib_idx):
    settings = context.scene.linkflow
    abs_path = bpy.path.abspath(lib.filepath)
    exists = os.path.exists(abs_path)
    is_fav = lib.get("linkflow_favorite", False)
    is_pinned = lib.get("linkflow_pinned", False)
    is_selected = (settings.selected_library_index == lib_idx)

    stats = utils.get_library_stats(lib)

    row = box.row(align=True)
    row.alignment = 'LEFT'

    # Status icon + name as select button
    icon = 'CHECKBOX_HLT' if exists else 'ERROR'
    select_op = row.operator("linkflow.select_library", text="", icon=icon, emboss=False)
    select_op.lib_index = lib_idx

    name_op = row.operator("linkflow.select_library", text=lib.name, emboss=False)
    name_op.lib_index = lib_idx

    # Stats
    row.label(text=f"[{stats['objects']}o, {stats['collections']}c, {stats['overrides']}ov]")

    # Favorite / Pin
    fav_op = row.operator("linkflow.toggle_favorite", text="", icon='SOLO_ON' if is_fav else 'SOLO_OFF', emboss=False)
    fav_op.lib_name = lib.name
    pin_op = row.operator("linkflow.toggle_pin", text="", icon='PINNED' if is_pinned else 'UNPINNED', emboss=False)
    pin_op.lib_name = lib.name

    # Details button
    op = row.operator("linkflow.set_dashboard_mode", text="", icon='INFO', emboss=False)
    op.mode = 'DETAILS'

    # Right-side actions
    sub = row.row(align=True)
    sub.alignment = 'RIGHT'

    if exists:
        open_op = sub.operator("linkflow.open_linked", text="", icon='LIBRARY_DATA_DIRECT', emboss=False)
        open_op.lib_name = lib.name
        rel_op = sub.operator("linkflow.reload_selected", text="", icon='FILE_REFRESH', emboss=False)
        rel_op.lib_name = lib.name
    else:
        sub.operator("linkflow.auto_search_folder", text="", icon='FILE_FOLDER', emboss=False)


# ===========================================================================
# DETAILS VIEW
# ===========================================================================

def draw_details_view(context, layout):
    settings = context.scene.linkflow
    lib = _get_selected_lib(context)

    if not lib:
        layout.label(text="Select a library from the list", icon='INFO')
        # Show library selector
        libs = list(bpy.data.libraries)
        if libs:
            row = layout.row(align=True)
            row.operator("linkflow.set_dashboard_mode", text="Back to Libraries", icon='LOOP_BACK').mode = 'LIBRARIES'
        return

    abs_path = bpy.path.abspath(lib.filepath)
    exists = os.path.exists(abs_path)
    is_fav = lib.get("linkflow_favorite", False)
    is_pinned = lib.get("linkflow_pinned", False)
    owner = lib.get("linkflow_owner", "")
    stats = utils.get_library_stats(lib)
    deps = utils.get_dependency_info(lib)

    # Header
    row = layout.row(align=True)
    row.operator("linkflow.set_dashboard_mode", text="", icon='LOOP_BACK').mode = 'LIBRARIES'
    row.label(text=lib.name, icon='LINK_BLEND')

    # Status
    box = layout.box()
    col = box.column(align=True)
    if exists:
        col.label(text="Status: Healthy", icon='CHECKBOX_HLT')
    else:
        col.label(text="Status: Missing", icon='ERROR')

    col.label(text=f"Path: {lib.filepath}")
    col.label(text=f"Absolute: {abs_path}")
    if exists:
        size = utils.get_library_file_size(lib)
        col.label(text=f"Size: {utils.format_file_size(size)}")
    col.label(text=f"Path Type: {'Absolute' if os.path.isabs(lib.filepath) else 'Relative'}")

    # Statistics
    box = layout.box()
    box.label(text="Statistics", icon='SHADERFX')
    col = box.column(align=True)
    col.label(text=f"Objects: {stats['objects']}")
    col.label(text=f"Collections: {stats['collections']}")
    col.label(text=f"Overrides: {stats['overrides']}")
    col.label(text=f"Users: {stats['users']}")
    if stats['broken_overrides']:
        col.label(text=f"Broken Overrides: {stats['broken_overrides']}", icon='ERROR')

    # Dependencies
    box = layout.box()
    box.label(text="Dependencies", icon='LINKED')
    col = box.column(align=True)
    col.label(text=f"Objects using: {len(deps['objects'])}")
    col.label(text=f"Collections using: {len(deps['collections'])}")
    col.label(text=f"Instances: {len(deps['instances'])}")
    col.label(text=f"Overrides: {len(deps['overrides'])}")

    # Owner
    if owner:
        box = layout.box()
        box.label(text=f"Owner: {owner}", icon='USER')

    # Actions
    layout.separator()
    row = layout.row(align=True)
    op = row.operator("linkflow.toggle_favorite", text="Favorite", icon='SOLO_ON' if is_fav else 'SOLO_OFF')
    op.lib_name = lib.name
    op = row.operator("linkflow.toggle_pin", text="Pin", icon='PINNED' if is_pinned else 'UNPINNED')
    op.lib_name = lib.name

    row = layout.row(align=True)
    if exists:
        op = row.operator("linkflow.open_linked", text="Open Library", icon='LIBRARY_DATA_DIRECT')
        op.lib_name = lib.name
    op = row.operator("linkflow.reload_selected", text="Reload", icon='FILE_REFRESH')
    op.lib_name = lib.name

    row = layout.row(align=True)
    op = row.operator("linkflow.copy_path", text="Copy Path", icon='COPYDOWN')
    op.full_path = False
    op.lib_name = lib.name
    op = row.operator("linkflow.copy_path", text="Copy Full Path", icon='COPYDOWN')
    op.full_path = True
    op.lib_name = lib.name


# ===========================================================================
# HEALTH DASHBOARD
# ===========================================================================

def draw_health_dashboard(context, layout):
    stats = utils.get_scene_statistics()
    score = utils.get_project_health_score()

    # Score
    box = layout.box()
    row = box.row()
    row.label(text=f"Project Health: {score}%", icon='HEART')

    # Progress bar (Blender 4.3+)
    try:
        row = box.row()
        row.progress(factor=score / 100.0, type='BAR')
    except Exception:
        bar = box.row()
        bar.label(text=f"{'█' * (score // 10)}{'░' * (10 - score // 10)}", icon='HEART')

    # Summary cards
    flow = layout.grid_flow(row_major=True, columns=2, even_columns=True, even_rows=True, align=True)

    def stat_card(parent, label, value, icon, alert=False):
        box = parent.box()
        col = box.column(align=True)
        col.label(text=str(value), icon=icon)
        col.label(text=label)

    stat_card(flow, "Healthy", stats['healthy'], 'CHECKBOX_HLT')
    stat_card(flow, "Missing", stats['missing'], 'ERROR', alert=stats['missing'] > 0)
    stat_card(flow, "Broken", stats['broken'], 'CANCEL', alert=stats['broken'] > 0)
    stat_card(flow, "Overrides", stats['total_overrides'], 'DECORATE_LIBRARY_OVERRIDE')

    # Issues
    if stats['duplicates'] or stats['unused_libraries'] or stats['absolute_paths']:
        box = layout.box()
        box.label(text="Issues", icon='ERROR')
        col = box.column(align=True)
        if stats['duplicates']:
            for path, names in stats['duplicates'].items():
                col.label(text=f"Duplicate: {', '.join(names)}", icon='COPY_ID')
        if stats['unused_libraries']:
            col.label(text=f"Unused: {', '.join(stats['unused_libraries'][:5])}", icon='UNLINKED')
            if len(stats['unused_libraries']) > 5:
                col.label(text=f"... and {len(stats['unused_libraries']) - 5} more")
        if stats['absolute_paths']:
            col.label(text=f"{stats['absolute_paths']} absolute paths (not relative)", icon='LONGDISPLAY')

    # Actions
    layout.separator()
    row = layout.row(align=True)
    row.operator("linkflow.health_check", text="Run Health Check", icon='PLAY')
    row.operator("linkflow.one_click_health", text="Full Report", icon='TEXT')

    row = layout.row(align=True)
    row.operator("linkflow.report_health", text="Generate Health Report", icon='FILE_TEXT')
    row.operator("linkflow.batch_diagnostics", text="Diagnostics", icon='SETTINGS')


# ===========================================================================
# STATISTICS VIEW
# ===========================================================================

def draw_statistics_view(context, layout):
    stats = utils.get_scene_statistics()

    row = layout.row(align=True)
    row.operator("linkflow.scene_analysis", text="Run Analysis", icon='PLAY')
    row.operator("linkflow.report_summary", text="Project Summary", icon='FILE_TEXT')

    flow = layout.grid_flow(row_major=True, columns=2, even_columns=True, even_rows=True, align=True)

    def stat_item(parent, label, value, icon):
        box = parent.box()
        col = box.column(align=True)
        col.label(text=str(value), icon=icon)
        col.label(text=label)

    stat_item(flow, "Linked Libraries", stats['total_libraries'], 'LINK_BLEND')
    stat_item(flow, "Linked Objects", stats['linked_objects'], 'OBJECT_DATA')
    stat_item(flow, "Linked Collections", stats['linked_collections'], 'OUTLINER_COLLECTION')
    stat_item(flow, "Overrides", stats['total_overrides'], 'DECORATE_LIBRARY_OVERRIDE')
    stat_item(flow, "Instances", stats['total_instances'], 'DUPLICATE')
    stat_item(flow, "Missing", stats['missing'], 'ERROR')
    stat_item(flow, "Broken", stats['broken'], 'CANCEL')
    stat_item(flow, "Unused", len(stats['unused_libraries']), 'UNLINKED')

    # Most used library
    most_used = None
    most_count = 0
    largest = None
    largest_size = 0

    for lib in bpy.data.libraries:
        deps = utils.get_dependency_info(lib)
        total = len(deps['objects']) + len(deps['collections']) + len(deps['instances']) + len(deps['overrides'])
        if total > most_count:
            most_count = total
            most_used = lib.name
        size = utils.get_library_file_size(lib)
        if size > largest_size:
            largest_size = size
            largest = lib.name

    box = layout.box()
    if most_used:
        box.label(text=f"Most Used: {most_used} ({most_count} refs)", icon='OBJECT_DATA')
    if largest:
        box.label(text=f"Largest: {largest} ({utils.format_file_size(largest_size)})", icon='FILE_BLEND')

    if stats['total_libraries'] > 0:
        usage = (stats['linked_objects'] + stats['linked_collections']) / stats['total_libraries']
        box.label(text=f"Avg Assets/Library: {usage:.1f}", icon='LINENUMBERS_ON')

    score = utils.get_project_health_score()
    box.label(text=f"Health Score: {score}%", icon='HEART')


# ===========================================================================
# OVERRIDES VIEW
# ===========================================================================

def draw_overrides_view(context, layout):
    broken = utils.find_broken_overrides()
    total_override_objs = sum(1 for o in bpy.data.objects if o.override_library)
    total_override_colls = sum(1 for c in bpy.data.collections if c.override_library)

    row = layout.row(align=True)
    row.label(text=f"Overrides: {total_override_objs + total_override_colls}", icon='DECORATE_LIBRARY_OVERRIDE')
    if broken:
        row.label(text=f"Broken: {len(broken)}", icon='ERROR')

    # Per-library breakdown
    box = layout.box()
    box.label(text="Library Override Counts", icon='LINENUMBERS_ON')
    for lib in bpy.data.libraries:
        overrides = utils.get_library_overrides(lib)
        if overrides:
            obj_count = len([o for o in overrides if isinstance(o, bpy.types.Object)])
            coll_count = len([o for o in overrides if isinstance(o, bpy.types.Collection)])
            box.label(text=f"  {lib.name}: {obj_count} obj, {coll_count} coll")

    if broken:
        box = layout.box()
        box.label(text=f"Broken Overrides", icon='CANCEL')
        for obj in broken[:10]:
            box.label(text=f"  {obj.name} ({obj.type})")
        if len(broken) > 10:
            box.label(text=f"  ... and {len(broken) - 10} more")

    # Actions
    layout.separator()
    row = layout.row(align=True)
    row.operator("linkflow.view_overrides", text="Select All", icon='RESTRICT_SELECT_OFF')
    row.operator("linkflow.find_missing_overrides", text="Find Broken", icon='VIEWZOOM')

    row = layout.row(align=True)
    row.operator("linkflow.sync_overrides", text="Sync All", icon='FILE_REFRESH')
    row.operator("linkflow.repair_broken_overrides", text="Repair Broken", icon='TOOL_SETTINGS')

    row = layout.row(align=True)
    row.operator("linkflow.report_overrides", text="Override Report", icon='FILE_TEXT')


# ===========================================================================
# REPORTS VIEW
# ===========================================================================

def draw_reports_view(context, layout):
    col = layout.column(align=True)

    col.label(text="Text Reports", icon='FILE_TEXT')
    col.operator("linkflow.report_library", text="Library Report")
    col.operator("linkflow.report_health", text="Health Report")
    col.operator("linkflow.report_missing", text="Missing File Report")
    col.operator("linkflow.report_overrides", text="Override Report")
    col.operator("linkflow.report_dependency", text="Dependency Report")
    col.operator("linkflow.report_summary", text="Project Summary")

    layout.separator()

    col = layout.column(align=True)
    col.label(text="CSV Reports", icon='FILE_TEXT')
    col.operator("linkflow.export_csv", text="Libraries CSV").report_type = 'LIBRARY'
    col.operator("linkflow.export_csv", text="Health CSV").report_type = 'HEALTH'
    col.operator("linkflow.export_csv", text="Overrides CSV").report_type = 'OVERRIDE'
    col.operator("linkflow.export_csv", text="Dependencies CSV").report_type = 'DEPENDENCY'

    layout.separator()

    col = layout.column(align=True)
    col.label(text="Quick Actions", icon='PLAY')
    col.operator("linkflow.one_click_health", text="Complete Health Report")
    col.operator("linkflow.scene_analysis", text="Scene Analysis")


# ===========================================================================
# HELPERS
# ===========================================================================

def _get_selected_lib(context):
    settings = context.scene.linkflow
    idx = settings.selected_library_index
    libs = list(bpy.data.libraries)
    if 0 <= idx < len(libs):
        return libs[idx]
    return None


def _get_filtered_libraries(context):
    settings = context.scene.linkflow
    query = settings.search_filter.lower().strip()
    libs = list(bpy.data.libraries)

    # Search filter
    if query:
        libs = [lib for lib in libs if query in lib.name.lower() or query in lib.filepath.lower()]

    # Status filter
    if settings.filter_status != 'ALL':
        filtered = []
        for lib in libs:
            abs_path = bpy.path.abspath(lib.filepath)
            exists = os.path.exists(abs_path)
            if settings.filter_status == 'HEALTHY' and exists:
                filtered.append(lib)
            elif settings.filter_status == 'MISSING' and not exists:
                filtered.append(lib)
        libs = filtered

    # Path type filter
    if settings.filter_path_type != 'ALL':
        filtered = []
        for lib in libs:
            is_abs = os.path.isabs(lib.filepath)
            if settings.filter_path_type == 'RELATIVE' and not is_abs:
                filtered.append(lib)
            elif settings.filter_path_type == 'ABSOLUTE' and is_abs:
                filtered.append(lib)
        libs = filtered

    # Favorites only
    if settings.show_favorites_only:
        libs = [lib for lib in libs if lib.get("linkflow_favorite", False)]

    # Sort
    reverse = settings.sort_reverse
    if settings.sort_by == 'NAME':
        libs.sort(key=lambda l: l.name.lower(), reverse=reverse)
    elif settings.sort_by == 'STATUS':
        def sort_key(lib):
            abs_path = bpy.path.abspath(lib.filepath)
            if not os.path.exists(abs_path):
                return 0
            return 1
        libs.sort(key=sort_key, reverse=reverse)
    elif settings.sort_by == 'PATH':
        libs.sort(key=lambda l: l.filepath.lower(), reverse=reverse)
    elif settings.sort_by == 'USERS':
        libs.sort(key=lambda l: len(utils.get_library_users(l)), reverse=not reverse)
    elif settings.sort_by == 'OVERRIDES':
        libs.sort(key=lambda l: len(utils.get_library_overrides(l)), reverse=not reverse)

    # Pinned libraries first
    pinned = [l for l in libs if l.get("linkflow_pinned", False)]
    unpinned = [l for l in libs if not l.get("linkflow_pinned", False)]
    libs = pinned + unpinned

    return libs


# ===========================================================================
# PIE MENU
# ===========================================================================

class OBJECT_MT_LinkFlow_pie(bpy.types.Menu):
    bl_label = "LinkFlow"

    def draw(self, context):
        pie = self.layout.menu_pie()

        pie.operator("linkflow.link_file", icon='LINK_BLEND')
        pie.operator("linkflow.create_override", icon='DECORATE_LIBRARY_OVERRIDE')

        pie.operator("linkflow.open_linked", icon='LIBRARY_DATA_DIRECT')
        pie.operator("linkflow.return_to_original", icon='BACK')

        pie.operator("linkflow.reload_selected", icon='FILE_REFRESH')
        pie.operator("linkflow.reload_all", icon='FILE_REFRESH')

        pie.operator("linkflow.copy_path", icon='COPYDOWN')
        pie.operator("linkflow.copy_path", text="Copy Full Path", icon='COPYDOWN').full_path = True


# ===========================================================================
# QUICK ACTIONS TOOLBAR (sub-panel within main panel)
# ===========================================================================

class VIEW3D_PT_LinkFlow_quick_actions(bpy.types.Panel):
    bl_label = "Quick Actions"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "LinkFlow"
    bl_parent_id = "VIEW3D_PT_LinkFlow"
    bl_options = {'DEFAULT_CLOSED'}
    bl_order = 100

    def draw(self, context):
        layout = self.layout

        row = layout.row(align=True)
        row.operator("linkflow.reload_all", text="Reload All", icon='FILE_REFRESH')
        row.operator("linkflow.batch_refresh", text="Refresh", icon='FILE_REFRESH')

        row = layout.row(align=True)
        row.operator("linkflow.batch_remove_unused", text="Remove Unused", icon='X')
        row.operator("linkflow.repair_broken_paths", text="Repair Paths", icon='TOOL_SETTINGS')

        row = layout.row(align=True)
        row.operator("linkflow.validate_paths", text="Validate", icon='CHECKBOX_HLT')
        row.operator("linkflow.verify_linked", text="Verify", icon='CHECKBOX_HLT')

        row = layout.row(align=True)
        row.operator("linkflow.health_check", text="Health Check", icon='HEART')
        row.operator("linkflow.one_click_health", text="Full Report", icon='TEXT')


# ===========================================================================
# RECENT LIBRARIES (sub-panel within main panel)
# ===========================================================================

class VIEW3D_PT_LinkFlow_recent(bpy.types.Panel):
    bl_label = "Recent Libraries"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "LinkFlow"
    bl_parent_id = "VIEW3D_PT_LinkFlow"
    bl_options = {'DEFAULT_CLOSED'}
    bl_order = 101

    def draw(self, context):
        layout = self.layout
        recent_names = utils.get_recent_libraries()

        if not recent_names:
            layout.label(text="No recent libraries", icon='INFO')
            return

        for name in recent_names:
            lib = bpy.data.libraries.get(name)
            if lib:
                row = layout.row(align=True)
                row.label(text="", icon='LINK_BLEND')
                row.prop(lib, "name", text="", emboss=False)


# ===========================================================================
# REGISTRATION
# ===========================================================================

classes = (
    OBJECT_MT_LinkFlow_pie,
    VIEW3D_PT_LinkFlow,
    VIEW3D_PT_LinkFlow_quick_actions,
    VIEW3D_PT_LinkFlow_recent,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
