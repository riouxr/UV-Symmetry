bl_info = {
    "name": "Mirror Vertices Using UVs",
    "author": "Blender Bob",
    "version": (1, 0, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > Symmetry",
    "category": "Mesh",
}

import bpy
import bmesh
from bpy.types import Operator, Panel
from mathutils import Vector
import mathutils

# ============================================================
# Core Operator
# ============================================================

class MESH_OT_mirror_by_uv(Operator):
    bl_idname = "mesh.mirror_by_uv"
    bl_label = "Mirror By UVs"
    bl_options = {'REGISTER', 'UNDO'}

    axis: bpy.props.EnumProperty(
        items=[('X', 'X', ''), ('Y', 'Y', ''), ('Z', 'Z', '')],
        default='X'
    )

    direction: bpy.props.EnumProperty(
        items=[
            ('LEFT_TO_RIGHT', 'Left → Right', ''),
            ('RIGHT_TO_LEFT', 'Right → Left', ''),
        ]
    )

    uv_tol: bpy.props.FloatProperty(
        name="UV Tolerance",
        default=1e-4,
        min=0.0
    )

    def execute(self, context):
        obj = context.active_object
        if not obj or obj.type != 'MESH':
            self.report({'ERROR'}, "Active object must be a mesh")
            return {'CANCELLED'}

        if obj.mode != 'EDIT':
            bpy.ops.object.mode_set(mode='EDIT')

        me = obj.data
        bm = bmesh.from_edit_mesh(me)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()

        uv_layer = bm.loops.layers.uv.active
        if not uv_layer:
            self.report({'ERROR'}, "Mesh has no active UV map")
            return {'CANCELLED'}

        axis_i = {'X': 0, 'Y': 1, 'Z': 2}[self.axis]

        # ------------------------------------------------------------
        # Compute average UV per vertex
        # ------------------------------------------------------------
        n_verts = len(bm.verts)
        sum_uv = [Vector((0.0, 0.0)) for _ in range(n_verts)]
        count_uv = [0] * n_verts

        for face in bm.faces:
            for loop in face.loops:
                vidx = loop.vert.index
                sum_uv[vidx] += loop[uv_layer].uv
                count_uv[vidx] += 1

        # ------------------------------------------------------------
        # Build KD-tree for UV lookup with tolerance
        # ------------------------------------------------------------
        kd = mathutils.kdtree.KDTree(n_verts)
        for i in range(n_verts):
            if count_uv[i] > 0:
                avg_uv = sum_uv[i] / count_uv[i]
                kd.insert(Vector((avg_uv.x, avg_uv.y, 0.0)), i)
        kd.balance()

        # ------------------------------------------------------------
        # Mirror using UV side as authority
        # ------------------------------------------------------------
        moved = 0
        used = set()

        for i, v in enumerate(bm.verts):
            if i in used:
                continue

            if count_uv[i] == 0:
                continue

            uv = sum_uv[i] / count_uv[i]
            u, vv = uv.x, uv.y

            # Skip center seam
            if abs(u - 0.5) <= self.uv_tol:
                continue

            # Direction filter
            if self.direction == 'LEFT_TO_RIGHT' and u > 0.5:
                continue
            if self.direction == 'RIGHT_TO_LEFT' and u < 0.5:
                continue

            # Mirror UV
            mu = 1.0 - u
            co_find = Vector((mu, vv, 0.0))

            # Find nearest
            found_co, dst_idx, dist = kd.find(co_find)
            if dist > self.uv_tol:
                continue

            dst = bm.verts[dst_idx]

            # Mirror position
            new_co = v.co.copy()
            new_co[axis_i] = -new_co[axis_i]
            dst.co = new_co

            used.add(i)
            used.add(dst_idx)
            moved += 1

        bmesh.update_edit_mesh(me)
        self.report({'INFO'}, f"Mirrored {moved} vertex pairs")
        return {'FINISHED'}


# ============================================================
# UI
# ============================================================

class VIEW3D_PT_mirror_by_uv(Panel):
    bl_label = "UV Symmetry"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Tool'

    def draw(self, context):
        layout = self.layout
        col = layout.column(align=True)
        col.prop(context.scene, "mirror_uv_axis", text="Axis")
        col.prop(context.scene, "mirror_uv_tol", text="UV Tolerance")
        col.separator()

        op = col.operator("mesh.mirror_by_uv", text="Mirror Left → Right")
        op.axis = context.scene.mirror_uv_axis
        op.uv_tol = context.scene.mirror_uv_tol
        op.direction = 'LEFT_TO_RIGHT'

        op = col.operator("mesh.mirror_by_uv", text="Mirror Right → Left")
        op.axis = context.scene.mirror_uv_axis
        op.uv_tol = context.scene.mirror_uv_tol
        op.direction = 'RIGHT_TO_LEFT'


# ============================================================
# Register
# ============================================================

classes = (
    MESH_OT_mirror_by_uv,
    VIEW3D_PT_mirror_by_uv,
)

def register():
    bpy.types.Scene.mirror_uv_axis = bpy.props.EnumProperty(
        items=[('X', 'X', ''), ('Y', 'Y', ''), ('Z', 'Z', '')],
        name="Mirror Axis",
        default='X'
    )
    bpy.types.Scene.mirror_uv_tol = bpy.props.FloatProperty(
        name="UV Tolerance",
        default=1e-4,
        min=0.0
    )
    for c in classes:
        bpy.utils.register_class(c)

def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.Scene.mirror_uv_axis
    del bpy.types.Scene.mirror_uv_tol

if __name__ == "__main__":
    register()