# ==============================================================================
#  Copyright (c) 2022-2023 Thomas Mathieson.
# ==============================================================================

# ##### BEGIN GPL LICENSE BLOCK #####
#
#  This program is free software; you can redistribute it and/or
#  modify it under the terms of the GNU General Public License
#  as published by the Free Software Foundation; either version 2
#  of the License, or (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program; if not, write to the Free Software Foundation,
#  Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301, USA.
#
# ##### END GPL LICENSE BLOCK #####
# <pep8 compliant>

bl_info = {
    "name": "Import OMSI map/cfg/sco/o3d files",
    "author": "Adam/Thomas Mathieson",
    "version": (1, 2, 2),
    "blender": (3, 1, 0),
    "location": "File > Import-Export",
    "description": "Import OMSI model .map, .cfg, .sco, and .o3d files along with their meshes, UVs, and materials",
    "wiki_url": "https://github.com/space928/Blender-O3D-IO-Public",
    "doc_url": "https://github.com/space928/Blender-O3D-IO-Public",
    "tracker_url": "https://github.com/space928/Blender-O3D-IO-Public/issues/new?assignees=&labels=bug%2C+needs"
                   "+triage&template=bug_report.md&title=",
    "category": "Import-Export"
}

from .o3d_io import io_o3d_import, io_o3d_export, io_omsi_tile, io_omsi_map_panel
import bpy
from mathutils import Matrix

from bpy_extras.io_utils import (
    ImportHelper,
    ExportHelper,
    axis_conversion,
)

from bpy.props import (BoolProperty,
                       EnumProperty,
                       FloatProperty,
                       StringProperty,
                       CollectionProperty,
                       IntProperty
                       )


def log(*args):
    print("[O3D_IO]", *args)


def make_annotations(cls):
    """
    Converts class fields to annotations if running with Blender 2.8

    Credit to: https://github.com/CGCookie/blender-addon-updater/pull/49
    :param cls: class to convert
    :return: converted class
    """
    if bpy.app.version < (2, 80):
        return cls
    if bpy.app.version >= (2, 93, 0):
        bl_props = {k: v for k, v in cls.__dict__.items() if isinstance(v, bpy.props._PropertyDeferred)}
    else:
        bl_props = {k: v for k, v in cls.__dict__.items() if isinstance(v, tuple)}
    # bl_props = {k: v for k, v in cls.__dict__.items() if isinstance(v, tuple)}
    if bl_props:
        if '__annotations__' not in cls.__dict__:
            setattr(cls, '__annotations__', {})
        annotations = cls.__dict__['__annotations__']
        for k, v in bl_props.items():
            annotations[k] = v
            delattr(cls, k)
    return cls


class ImportModelCFG(bpy.types.Operator, ImportHelper):
    """Imports an OMSI model file from a CFG, SCO, or O3D file"""
    bl_idname = "import_scene.omsi_model_cfg"
    bl_label = "Import OMSI Model.cfg"
    bl_options = {'PRESET', 'UNDO'}

    # ImportHelper mixin class uses this
    filename_ext = ".o3d"

    import_custom_normals = BoolProperty(
        name="Import custom normals",
        description="Import the mesh normals as Blender custom split normals. This allows the original normal data to "
                    "be preserved correctly but can be harder to edit later.",
        default=True
    )

    filter_glob = StringProperty(
        default="*.cfg;*.sco;*.o3d;*.rdy",
        options={'HIDDEN'},
    )

    import_x = BoolProperty(
        name="Import .x files",
        description="Attempt to import .x files, this can be buggy and only works if you have the correct .x importer "
                    "already installed.",
        default=True,
    )

    override_text_encoding = StringProperty(
        name="Override text encoding (leave blank for default)",
        description="If you are having issues with some letters/accents in object names not importing correctly, try "
                    "adjusting this. Sometimes model cfg files are encoded with an unusual encoding scheme. This "
                    "usually depends on the region/language of the computer used to make the cfg file. For western "
                    "Europe try: 'cp-1252', for Eastern Europe (Cyrillic languages) try: 'cp-1251', for a full list of "
                    "supported encodings check this website: "
                    "https://docs.python.org/3/library/codecs.html#standard-encodings",
        default="",
    )

    hide_lods = BoolProperty(
        name="Hide additional LODs",
        description="Hides any meshes in LODs other than the highest quality one.",
        default=True,
    )

    parent_collection = StringProperty(
        name="Parent collection (leave blank for default)",
        description="When set, this will place all the imported objects in the specified collection. If a collection "
                    "with the specified name does not exist, it will be created.",
        default=""
    )

    # Selected files
    files = CollectionProperty(type=bpy.types.PropertyGroup)

    def execute(self, context):
        """
        Imports the selected CFG/SCO/O3D file
        :param context: blender context
        :return: success message
        """
        context.window.cursor_set('WAIT')

        # Find or create the parent collection
        parent_collection = None
        if self.parent_collection != "":
            if bpy.app.version < (2, 80):
                if self.parent_collection not in bpy.data.groups:
                    parent_collection = bpy.data.groups.new(self.parent_collection)
                else:
                    parent_collection = bpy.data.groups[self.parent_collection]
            else:
                if self.parent_collection not in bpy.data.collections:
                    parent_collection = bpy.data.collections.new(self.parent_collection)
                    bpy.context.scene.collection.children.link(parent_collection)
                else:
                    parent_collection = bpy.data.collections[self.parent_collection]

        io_o3d_import.do_import(self.filepath, context, self.import_x, self.override_text_encoding, self.hide_lods,
                                import_lods=True, parent_collection=parent_collection,
                                split_normals=self.import_custom_normals)
        context.window.cursor_set('DEFAULT')

        return {'FINISHED'}


def _export_settings_path():
    import os
    config_dir = bpy.utils.user_resource('CONFIG', path='blender_o3d_io', create=True)
    return os.path.join(config_dir, "export_settings.json")


def _load_export_settings():
    import json
    import os
    path = _export_settings_path()
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception as e:
        log("Failed to load export settings: {0}".format(e))
        return {}


def _save_export_settings(data):
    import json
    path = _export_settings_path()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        log("Failed to save export settings: {0}".format(e))


class OMSITextureAlphaItem(bpy.types.PropertyGroup):
    texture_name = StringProperty(name="Texture", default="")
    alpha_mode = EnumProperty(
        name="Alpha",
        items=[
            ('0', "0 (None)", "No [matl_alpha] tag"),
            ('1', "1 (Clip)", "Write [matl_alpha] 1"),
            ('2', "2 (Blend)", "Write [matl_alpha] 2"),
        ],
        default='0',
    )


def _populate_texture_alphas(op, context):
    import os
    from .o3d_io import o3d_node_shader_utils

    existing = {item.texture_name: item.alpha_mode for item in op.sco_texture_alphas}
    op.sco_texture_alphas.clear()

    obs = context.selected_objects if op.use_selection else context.scene.objects
    seen = set()
    for ob in obs:
        if "skip_export" in ob or ob.type != 'MESH' or ob.data is None:
            continue
        for mat_blender in ob.data.materials:
            if mat_blender is None:
                continue
            mat = o3d_node_shader_utils.PrincipledBSDFWrapper(mat_blender, is_readonly=True)
            if mat.base_color_texture is None or mat.base_color_texture.image is None:
                continue
            tex_name = os.path.basename(mat.base_color_texture.image.filepath)
            if not tex_name or tex_name in seen:
                continue
            seen.add(tex_name)

            if tex_name in existing:
                default_mode = existing[tex_name]
            elif mat.alpha_texture is not None and mat.alpha_texture.image is not None:
                default_mode = '1' if getattr(mat_blender, "blend_method", "") == "CLIP" else '2'
            else:
                default_mode = '0'

            item = op.sco_texture_alphas.add()
            item.name = tex_name
            item.texture_name = tex_name
            item.alpha_mode = default_mode


class ExportRefreshTextureAlphas(bpy.types.Operator):
    """Refresh the list of textures from exported objects"""
    bl_idname = "export_scene.omsi_refresh_texture_alphas"
    bl_label = "Refresh Textures"
    bl_options = {'INTERNAL'}

    def execute(self, context):
        op = getattr(context, "active_operator", None)
        if op is None and context.space_data is not None:
            op = getattr(context.space_data, "active_operator", None)
        if op is not None and hasattr(op, "sco_texture_alphas"):
            _populate_texture_alphas(op, context)
        return {'FINISHED'}


class OMSIGroupLine(bpy.types.PropertyGroup):
    value = StringProperty(name="Group", default="")


class ExportAddGroupLine(bpy.types.Operator):
    """Add a line to the SCO [groups] list"""
    bl_idname = "export_scene.omsi_add_group_line"
    bl_label = "Add Group Line"
    bl_options = {'INTERNAL'}

    def execute(self, context):
        op = getattr(context, "active_operator", None)
        if op is None and context.space_data is not None:
            op = getattr(context.space_data, "active_operator", None)
        if op is not None and hasattr(op, "sco_groups"):
            op.sco_groups.add()
        return {'FINISHED'}


class ExportRemoveGroupLine(bpy.types.Operator):
    """Remove a line from the SCO [groups] list"""
    bl_idname = "export_scene.omsi_remove_group_line"
    bl_label = "Remove Group Line"
    bl_options = {'INTERNAL'}

    index = IntProperty(default=0)

    def execute(self, context):
        op = getattr(context, "active_operator", None)
        if op is None and context.space_data is not None:
            op = getattr(context.space_data, "active_operator", None)
        if op is not None and hasattr(op, "sco_groups") and 0 <= self.index < len(op.sco_groups):
            op.sco_groups.remove(self.index)
        return {'FINISHED'}


#if not (bpy.app.version[0] < 3 and bpy.app.version[1] < 80):
#    @orientation_helper(axis_forward='Y', axis_up='Z')
class ExportModelCFG(bpy.types.Operator, ExportHelper):
    """Exports an OMSI model file as an O3D or SCO file"""
    bl_idname = "export_scene.omsi_model_cfg"
    bl_label = "Export OMSI Model.cfg"

    filename_ext = ".o3d"
    check_extension = None

    filter_glob = StringProperty(
        default="*.cfg;*.sco;*.o3d",
        options={'HIDDEN'},
    )
    export_format = EnumProperty(
        name="Format",
        description="Choose whether to export as O3D or SCO",
        items=[
            ('O3D', "o3d", "Standard O3D export"),
            ('SCO', "sco", "Export SCO file with metadata and O3D mesh"),
        ],
        default='O3D',
    )
    export_custom_normals = BoolProperty(
        name="Export custom normals",
        description="Export Blender custom split normals as the mesh normals. This allows for higher fidelity normals "
                    "to be exported.",
        default=True
    )
    use_selection = BoolProperty(
        name="Selection Only",
        description="Export selected objects only",
        default=True,
    )
    global_scale = FloatProperty(
        name="Scale",
        min=0.01,
        max=1000.0,
        default=1.0,
    )
    o3d_version = IntProperty(
        name="O3D Version",
        min=1,
        max=7,
        default=7,
    )
    sco_o3d_name = StringProperty(
        name="O3D Name",
        description="Name of the exported .o3d file (leave blank to use default name)",
        default="",
    )
    sco_friendly_name = StringProperty(
        name="Friendly Name",
        description="Value for [friendlyname] in the .sco file (leave blank to use file name)",
        default="",
    )
    sco_fixed = BoolProperty(
        name="Fixed",
        description="Add the [fixed] tag to the .sco file",
        default=False,
    )
    sco_complexity = IntProperty(
        name="Complexity",
        description="Value for [complexity] in the .sco file (0-4)",
        min=0,
        max=4,
        default=0,
    )
    sco_groups = CollectionProperty(
        type=OMSIGroupLine,
        name="Groups",
        description="Lines written under [groups] in the .sco file",
    )
    sco_texture_alphas = CollectionProperty(
        type=OMSITextureAlphaItem,
        name="Texture Alphas",
        description="Per-texture [matl_alpha] override for the .sco file",
    )

    def invoke(self, context, event):
        settings = _load_export_settings()
        if "export_format" in settings and settings["export_format"] in ('O3D', 'SCO'):
            self.export_format = settings["export_format"]
        if "use_selection" in settings:
            self.use_selection = bool(settings["use_selection"])
        if "export_custom_normals" in settings:
            self.export_custom_normals = bool(settings["export_custom_normals"])
        if "global_scale" in settings:
            self.global_scale = float(settings["global_scale"])
        if "o3d_version" in settings:
            self.o3d_version = int(settings["o3d_version"])
        if "sco_fixed" in settings:
            self.sco_fixed = bool(settings["sco_fixed"])
        if "sco_complexity" in settings:
            self.sco_complexity = int(settings["sco_complexity"])

        # Never persist o3d_name or friendly_name across sessions
        self.sco_o3d_name = ""
        self.sco_friendly_name = ""

        saved_groups = settings.get("sco_groups")
        if isinstance(saved_groups, list):
            self.sco_groups.clear()
            for line in saved_groups:
                item = self.sco_groups.add()
                item.value = str(line)
        if len(self.sco_groups) == 0:
            item = self.sco_groups.add()
            item.value = ""

        self.sco_texture_alphas.clear()
        _populate_texture_alphas(self, context)

        return ExportHelper.invoke(self, context, event)

    def execute(self, context):
        import os

        context.window.cursor_set('WAIT')

        group_lines = [g.value for g in self.sco_groups if g.value.strip() != ""]
        _save_export_settings({
            "export_format": self.export_format,
            "use_selection": self.use_selection,
            "export_custom_normals": self.export_custom_normals,
            "global_scale": self.global_scale,
            "o3d_version": self.o3d_version,
            "sco_fixed": self.sco_fixed,
            "sco_complexity": self.sco_complexity,
            "sco_groups": group_lines,
        })

        target_ext = ".sco" if self.export_format == 'SCO' else ".o3d"
        base, ext = os.path.splitext(self.filepath)
        filepath = base + target_ext if ext.lower() != target_ext else self.filepath

        sco_options = None
        if self.export_format == 'SCO':
            texture_alphas = {
                item.texture_name: int(item.alpha_mode)
                for item in self.sco_texture_alphas
                if item.texture_name
            }
            sco_options = {
                "o3d_name": self.sco_o3d_name.strip(),
                "friendly_name": self.sco_friendly_name.strip(),
                "fixed": self.sco_fixed,
                "complexity": self.sco_complexity,
                "groups": group_lines,
                "texture_alphas": texture_alphas,
            }

        global_matrix = Matrix.Scale(self.global_scale, 4)
        io_o3d_export.do_export(filepath, context, global_matrix, self.use_selection, self.o3d_version,
                                self.export_custom_normals, export_format=self.export_format,
                                sco_options=sco_options)

        context.window.cursor_set('DEFAULT')

        return {'FINISHED'}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = False

        row = layout.row(align=True)
        row.prop(self, "export_format", expand=True)

        layout.separator()
        layout.prop(self, "use_selection")
        layout.prop(self, "export_custom_normals")
        layout.prop(self, "global_scale")
        layout.prop(self, "o3d_version")

        if self.export_format == 'SCO':
            layout.separator()
            box = layout.box()
            box.label(text="SCO Options")
            box.prop(self, "sco_o3d_name")
            box.prop(self, "sco_friendly_name")
            box.prop(self, "sco_fixed")
            box.prop(self, "sco_complexity")

            groups_box = box.box()
            header = groups_box.row(align=True)
            header.label(text="Groups")
            header.operator(ExportAddGroupLine.bl_idname, text="", icon='ADD')
            for i, item in enumerate(self.sco_groups):
                row = groups_box.row(align=True)
                row.prop(item, "value", text="")
                rm = row.operator(ExportRemoveGroupLine.bl_idname, text="", icon='REMOVE')
                rm.index = i

            alpha_box = box.box()
            alpha_header = alpha_box.row(align=True)
            alpha_header.label(text="Texture Alpha ([matl_alpha])")
            alpha_header.operator(ExportRefreshTextureAlphas.bl_idname, text="", icon='FILE_REFRESH')
            if len(self.sco_texture_alphas) == 0:
                alpha_box.label(text="No textures found")
            else:
                for item in self.sco_texture_alphas:
                    row = alpha_box.row(align=True)
                    row.label(text=item.texture_name)
                    row.prop(item, "alpha_mode", text="")


class ImportOMSITile(bpy.types.Operator, ImportHelper):
    """Imports an OMSI map file from a .map/.cfg file"""
    bl_idname = "import_scene.omsi_tile"
    bl_label = "Import OMSI tile.map/global.cfg"
    bl_options = {'PRESET', 'UNDO'}

    # ImportHelper mixin class uses this
    filename_ext = ".map"

    filter_glob = StringProperty(
        default="*.map;*.cfg",
        options={'HIDDEN'},
    )

    import_scos = BoolProperty(
        name="Import SCOs",
        description="Import the SCO files",
        default=False
    )

    import_splines = BoolProperty(
        name="Import Splines",
        description="Import the map's splines",
        default=False
    )

    spline_tess_dist = FloatProperty(
        name="Spline Tesselation Precision",
        description="The minimum distance between spline segments",
        min=0.1,
        max=1000.0,
        default=6.0,
    )

    spline_curve_sag = FloatProperty(
        name="Spline Tesselation Curve Precision",
        description="The minimum sag distance between the curve and the tessellated segment. Note that this is used in "
                    "combination with the above setting, whichever is lower is used by the tessellator.",
        min=0.0005,
        max=1.0,
        default=0.005,
    )

    import_x = BoolProperty(
        name="Import .x Files",
        description="Attempt to import .x files, this can be buggy and only works if you have the correct .x importer "
                    "already installed.",
        default=True,
    )

    centre_x = IntProperty(
        name="Centre Tile X",
        description="When loading a global.cfg file, the x coordinate of the first tile to load.",
        default=0
    )
    centre_y = IntProperty(
        name="Centre Tile Y",
        description="When loading a global.cfg file, the y coordinate of the first tile to load.",
        default=0
    )
    load_radius = IntProperty(
        name="Load Radius",
        description="When loading a global.cfg file, how many tiles around the centre tile to load. Set to 0 to only "
                    "load the centre tile, 1 loads the centre tile and it's 4 neighbours, 2 loads the centre tile and "
                    "it's 8 neighbours...",
        default=999999,
        min=0
    )

    # Selected files
    files = CollectionProperty(type=bpy.types.PropertyGroup)

    def execute(self, context):
        """
        Imports the selected map file
        :param context: blender context
        :return: success message
        """
        context.window.cursor_set('WAIT')
        io_omsi_tile.do_import(context, self.filepath, self.import_scos, self.import_splines, self.spline_tess_dist,
                               self.spline_curve_sag, self.import_x, self.centre_x, self.centre_y, self.load_radius)
        context.window.cursor_set('DEFAULT')

        return {'FINISHED'}


def menu_func_import(self, context):
    self.layout.operator(ImportModelCFG.bl_idname, text="OMSI Model Config (*.cfg, *.sco, *.o3d)")


def menu_func_export(self, context):
    self.layout.operator(ExportModelCFG.bl_idname, text="OMSI Model Config (*.cfg, *.sco, *.o3d)")


def menu_func_import_tile(self, context):
    self.layout.operator(ImportOMSITile.bl_idname, text="OMSI Map Tile (*.map)")


classes = [
    OMSIGroupLine,
    OMSITextureAlphaItem,
    ExportAddGroupLine,
    ExportRemoveGroupLine,
    ExportRefreshTextureAlphas,
    ImportModelCFG,
    ExportModelCFG,
    ImportOMSITile
]


def register():
    all_classes = classes[:]
    all_classes.extend(io_omsi_map_panel.get_classes())
    log("Registering Blender-O3D-IO version: {0}...".format(bl_info["version"]))
    for cls in all_classes:
        try:
            cls = make_annotations(cls)
            bpy.utils.register_class(cls)
        except:
            log("Failed to register {0}".format(cls))

    io_omsi_map_panel.register()

    # Compat with 2.7x and 3.x
    if bpy.app.version[0] < 3 and bpy.app.version[1] < 80:
        bpy.types.INFO_MT_file_import.append(menu_func_import)
        bpy.types.INFO_MT_file_export.append(menu_func_export)
        bpy.types.INFO_MT_file_import.append(menu_func_import_tile)
    else:
        bpy.types.TOPBAR_MT_file_import.append(menu_func_import)
        bpy.types.TOPBAR_MT_file_export.append(menu_func_export)
        bpy.types.TOPBAR_MT_file_import.append(menu_func_import_tile)


def unregister():
    all_classes = classes[:]
    all_classes.extend(io_omsi_map_panel.get_classes())
    for cls in all_classes[::-1]:
        try:
            bpy.utils.unregister_class(cls)
        except:
            log("Failed to unregister {0}".format(cls))

    io_omsi_map_panel.unregister()

    # Compat with 2.7x and 3.x
    if bpy.app.version[0] < 3 and bpy.app.version[1] < 80:
        bpy.types.INFO_MT_file_import.remove(menu_func_import)
        bpy.types.INFO_MT_file_export.remove(menu_func_export)
        bpy.types.INFO_MT_file_import.remove(menu_func_import_tile)
    else:
        bpy.types.TOPBAR_MT_file_import.remove(menu_func_import)
        bpy.types.TOPBAR_MT_file_export.remove(menu_func_export)
        bpy.types.TOPBAR_MT_file_import.remove(menu_func_import_tile)


if __name__ == "__main__":
    register()
