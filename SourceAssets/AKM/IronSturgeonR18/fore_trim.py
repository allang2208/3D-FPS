"""Dress the existing raked front joint of the Red Ridge cosmetic."""

import math


BINDING = "R16 | Graphite and copper lead binding"
RING_SIZE = 120


def finish_fore_seam(parts, base_material, layer_material) -> dict:
    band = parts[BINDING]
    mesh = band.data
    n = RING_SIZE
    if len(mesh.vertices) != 10 * n or len(mesh.polygons) != 9 * n:
        raise ValueError(f"Expected the ten-ring Red Ridge joint on {band.name}")

    base_slot = mesh.materials.find(base_material.name)
    if base_slot < 0:
        raise ValueError(f"Missing graphite finish on {band.name}")
    copper_slot = mesh.materials.find(layer_material.name)
    if copper_slot < 0:
        copper_slot = len(mesh.materials)
        mesh.materials.append(layer_material)

    normals = [normal.vector.copy() for normal in mesh.corner_normals]
    vertices = mesh.vertices
    for k in range(n):
        # Rings 3 and 6 are the actual crests sampled from the two skins.
        # Rings 0 and 1 define the radial direction, including the R17 rake.
        front = vertices[3 * n + k].co
        back = vertices[6 * n + k].co
        radial_step = vertices[n + k].co - vertices[k].co
        flank = math.cos(math.tau * k / n) ** 2
        width = .28 + .48 * flank
        # Dress the forward crest into a broad land and a small rolled bevel.
        # Both stay underneath the line between the original crests. The
        # rear graphite bank rises out of the shallow recess after the bevel.
        vertices[4 * n + k].co = front.lerp(back, .71 * width) - .025 * radial_step
        vertices[5 * n + k].co = front.lerp(back, width) - (.15 + .15 * flank) * radial_step
    mesh.update()

    # Place the UV break under the joint. The R16 copper return occupies
    # V=.132..204. Map distance along and across the strip at equal texel
    # density on its 4096 x 1024 chart, including the rolled face.
    sole = 3 * n // 4
    perimeter = [0.]
    for step in range(n):
        k = (sole + step) % n
        a = vertices[3 * n + k].co
        b = vertices[3 * n + (k + 1) % n].co
        perimeter.append(perimeter[-1] + (a - b).length)
    uv = mesh.uv_layers.active.data
    for row in (3, 4):
        for k in range(n):
            face = mesh.polygons[row * n + k]
            face.material_index = copper_slot
            for index in face.loop_indices:
                vertex = mesh.loops[index].vertex_index
                ring, angle = divmod(vertex, n)
                step = (k - sole) % n + int(angle != k)
                across = sum((vertices[r * n + angle].co - vertices[(r - 1) * n + angle].co).length
                             for r in range(4, ring + 1))
                uv[index].uv = (.25 + 1.5 * perimeter[step], .163 + 6. * across)

    # R17 carries custom normals. Keep the exterior shading into the two
    # graphite shoulders, and follow the redressed bevel between them.
    def hoop_normal(row, angle):
        before = mesh.polygons[row * n + (angle - 1) % n].normal
        after = mesh.polygons[row * n + angle].normal
        return (before + after).normalized()

    for row in range(2, 7):
        for k in range(n):
            face = mesh.polygons[row * n + k]
            if row in (2, 5):
                face.material_index = base_slot
            for index in face.loop_indices:
                ring, angle = divmod(mesh.loops[index].vertex_index, n)
                if not 3 <= ring <= 6:
                    continue
                neighbour = row - 1 if ring == row else row + 1
                normal = hoop_normal(row, angle)
                normals[index] = normal.lerp(hoop_normal(neighbour, angle), .23).normalized()
    mesh.normals_split_custom_set(normals)
    mesh.update()

    widths = [(vertices[5 * n + k].co - vertices[3 * n + k].co).length for k in range(n)]
    return {
        "binding": band.name,
        "finish": layer_material.name,
        "copper_faces": 2 * n,
        "side_width_mm": [round(1000. * widths[k], 3) for k in (0, n // 2)],
        "crown_and_sole_width_mm": [round(1000. * widths[k], 3) for k in (n // 4, sole)],
    }
