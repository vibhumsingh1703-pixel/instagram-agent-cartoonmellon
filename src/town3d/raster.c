/* A small software renderer for the town reels: smooth shading, soft shadows, ambient occlusion,
 * supersampled edges and soft particles. It needs no graphics card, so it runs on any build server. */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define SM 1536            /* shadow map size */
#define PLANES 9           /* 1/z, world x y z, normal x y z, u, v */

typedef struct {
    int32_t ntri, nmat, ntex, npoint, nsprite;
    const float *verts;        /* ntri * 3 * 8: position, normal, uv (world space) */
    const int32_t *tri_mat;
    const float *mats;         /* nmat * 8: r g b, emissive, texture, shine, casts shadow, - */
    const uint8_t **tex;
    const int32_t *tex_size;   /* ntex * 2 */
    const float *points;       /* npoint * 7: position, rgb, radius */
    const float *sprites;      /* nsprite * 10: position, radius, rgb, alpha, additive, hard */
    float cam[12];             /* right, up, forward, position */
    float focal, near_z;
    float sun[3], sun_col[3], sky_col[3], ground_col[3];
    float shadow_center[3], shadow_radius, shadow_strength;
    float ao_strength, ao_radius;
    float fog_col[3], fog_start, fog_end;
} Frame;

typedef struct { float p[PLANES][3]; int32_t mat; } Tri;
typedef struct { float w[3], n[3], uv[2], v[3]; } Vtx;

static Tri *tris; static int tris_cap;
static int32_t *ids; static float *zis; static int vis_cap;
static float *smap, *ao, *aoz, *ao2;
static int ao_cap;

static inline float dot3(const float *a, const float *b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
static inline void norm3(float *a) {
    float l = sqrtf(dot3(a, a));
    if (l > 1e-12f) { a[0] /= l; a[1] /= l; a[2] /= l; }
}
static inline float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }

static void raster_tri(int W, int H, const float sx[3], const float sy[3], const float attr[3][PLANES], int32_t mat,
                       int *ntri) {
    float area = (sx[1] - sx[0]) * (sy[2] - sy[0]) - (sx[2] - sx[0]) * (sy[1] - sy[0]);
    if (fabsf(area) < 1e-6f) return;
    float minx = fminf(sx[0], fminf(sx[1], sx[2])), maxx = fmaxf(sx[0], fmaxf(sx[1], sx[2]));
    float miny = fminf(sy[0], fminf(sy[1], sy[2])), maxy = fmaxf(sy[0], fmaxf(sy[1], sy[2]));
    if (maxx < 0 || maxy < 0 || minx >= W || miny >= H) return;
    int x0 = (int)fmaxf(0, floorf(minx)), x1 = (int)fminf(W - 1, ceilf(maxx));
    int y0 = (int)fmaxf(0, floorf(miny)), y1 = (int)fminf(H - 1, ceilf(maxy));
    if (*ntri >= tris_cap) return;
    Tri *t = &tris[*ntri];
    t->mat = mat;
    float inv = 1.0f / area;
    for (int k = 0; k < PLANES; k++) {
        float a = attr[0][k], b = attr[1][k], c = attr[2][k];
        float A = ((b - a) * (sy[2] - sy[0]) - (c - a) * (sy[1] - sy[0])) * inv;
        float B = ((c - a) * (sx[1] - sx[0]) - (b - a) * (sx[2] - sx[0])) * inv;
        t->p[k][0] = A; t->p[k][1] = B; t->p[k][2] = a - A * sx[0] - B * sy[0];
    }
    float ex[3], ey[3], ec[3];
    for (int e = 0; e < 3; e++) {
        int i = e, j = (e + 1) % 3;
        ex[e] = -(sy[j] - sy[i]) * inv; ey[e] = (sx[j] - sx[i]) * inv;
        ec[e] = -(ex[e] * sx[i] + ey[e] * sy[i]);
    }
    int32_t id = (*ntri)++;
    for (int y = y0; y <= y1; y++) {
        float py = y + 0.5f, lo = x0, hi = x1;
        /* the span of this row that lies inside all three edges */
        for (int e = 0; e < 3; e++) {
            float base = ey[e] * py + ec[e];
            if (ex[e] > 1e-12f) lo = fmaxf(lo, ceilf(-base / ex[e] - 0.5f - 1e-3f));
            else if (ex[e] < -1e-12f) hi = fminf(hi, floorf(-base / ex[e] - 0.5f + 1e-3f));
            else if (base < 0) hi = -1;
        }
        if (hi < lo) continue;
        float zi = t->p[0][0] * (lo + 0.5f) + t->p[0][1] * py + t->p[0][2], dz = t->p[0][0];
        float *zrow = zis + (size_t)y * W; int32_t *irow = ids + (size_t)y * W;
        for (int x = (int)lo; x <= (int)hi; x++, zi += dz)
            if (zi > zrow[x]) { zrow[x] = zi; irow[x] = id; }
    }
}

static void shadow_tri(const float a[3], const float b[3], const float c[3]) {
    float area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]);
    if (fabsf(area) < 1e-9f) return;
    float inv = 1.0f / area;
    int x0 = (int)fmaxf(0, floorf(fminf(a[0], fminf(b[0], c[0])))), x1 = (int)fminf(SM - 1, ceilf(fmaxf(a[0], fmaxf(b[0], c[0]))));
    int y0 = (int)fmaxf(0, floorf(fminf(a[1], fminf(b[1], c[1])))), y1 = (int)fminf(SM - 1, ceilf(fmaxf(a[1], fmaxf(b[1], c[1]))));
    for (int y = y0; y <= y1; y++) {
        float py = y + 0.5f;
        for (int x = x0; x <= x1; x++) {
            float px = x + 0.5f;
            float u = ((px - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (py - a[1])) * inv;
            float v = ((b[0] - a[0]) * (py - a[1]) - (px - a[0]) * (b[1] - a[1])) * inv;
            if (u < -1e-4f || v < -1e-4f || u + v > 1.0001f) continue;
            float d = a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2]);
            if (d > smap[y * SM + x]) smap[y * SM + x] = d;
        }
    }
}

/* how much of the sun reaches a point: 1 lit, 0 shaded, with a soft edge */
static float sunlight(float x, float y, float d) {
    static const float off[4][2] = {{-1.6f, -0.6f}, {0.6f, -1.6f}, {1.6f, 0.6f}, {-0.6f, 1.6f}};
    float sum = 0;
    for (int k = 0; k < 4; k++) {
        float fx = x + off[k][0] - 0.5f, fy = y + off[k][1] - 0.5f;
        int ix = (int)floorf(fx), iy = (int)floorf(fy);
        if (ix < 0 || iy < 0 || ix >= SM - 1 || iy >= SM - 1) { sum += 1; continue; }
        float ax = fx - ix, ay = fy - iy;
        const float *s = smap + iy * SM + ix;
        float a = s[0] > d, b = s[1] > d, c = s[SM] > d, e = s[SM + 1] > d;
        sum += 1 - ((a * (1 - ax) + b * ax) * (1 - ay) + (c * (1 - ax) + e * ax) * ay);
    }
    return sum * 0.25f;
}

typedef struct { float u[3], v[3], l[3]; } LightBasis;

static void shade(const Frame *f, const LightBasis *lb, const Tri *t, float px, float py, float occlusion, float out[3]) {
    float zi = t->p[0][0] * px + t->p[0][1] * py + t->p[0][2];
    if (zi < 1e-6f) zi = 1e-6f;
    float z = 1.0f / zi, a[8];
    for (int k = 0; k < 8; k++) a[k] = (t->p[k + 1][0] * px + t->p[k + 1][1] * py + t->p[k + 1][2]) * z;
    float w[3] = {a[0], a[1], a[2]}, n[3] = {a[3], a[4], a[5]};
    norm3(n);
    const float *m = f->mats + (size_t)t->mat * 8;
    float alb[3] = {m[0], m[1], m[2]};
    int tex = (int)m[4];
    if (tex >= 0 && tex < f->ntex) {
        int tw = f->tex_size[tex * 2], th = f->tex_size[tex * 2 + 1];
        float u = clampf(a[6], 0, 1) * tw - 0.5f, v = clampf(a[7], 0, 1) * th - 0.5f;
        u = clampf(u, 0, tw - 1.001f); v = clampf(v, 0, th - 1.001f);
        int iu = (int)u, iv = (int)v;
        float ax = u - iu, ay = v - iv;
        const uint8_t *p = f->tex[tex] + ((size_t)iv * tw + iu) * 3;
        for (int c = 0; c < 3; c++)
            alb[c] = (p[c] * (1 - ax) + p[c + 3] * ax) * (1 - ay) + (p[c + tw * 3] * (1 - ax) + p[c + tw * 3 + 3] * ax) * ay;
    }
    const float *cam = f->cam;
    float view[3] = {cam[9] - w[0], cam[10] - w[1], cam[11] - w[2]};
    norm3(view);
    if (dot3(n, view) < 0) { n[0] = -n[0]; n[1] = -n[1]; n[2] = -n[2]; }
    float col[3];
    float emit = m[3];
    if (emit >= 0.999f) {
        for (int c = 0; c < 3; c++) col[c] = alb[c];
    } else {
        float hemi = n[1] * 0.5f + 0.5f;
        float ndl = dot3(n, f->sun);
        float wrap = clampf((ndl + 0.25f) / 1.25f, 0, 1);
        float lit = 1.0f;
        if (ndl > -0.25f) {
            float o[3] = {w[0] + n[0] * 0.035f - f->shadow_center[0], w[1] + n[1] * 0.035f - f->shadow_center[1],
                          w[2] + n[2] * 0.035f - f->shadow_center[2]};
            float scale = 0.5f * SM / f->shadow_radius;
            float sx = dot3(o, lb->u) * scale + SM * 0.5f, sy = dot3(o, lb->v) * scale + SM * 0.5f;
            lit = sunlight(sx, sy, dot3(o, lb->l) + 0.03f);
        }
        float direct = wrap * (1 - f->shadow_strength * (1 - lit));
        float amb_ao = occlusion, dir_ao = 0.55f + 0.45f * occlusion;
        float light[3];
        for (int c = 0; c < 3; c++)
            light[c] = (f->ground_col[c] * (1 - hemi) + f->sky_col[c] * hemi) * amb_ao + f->sun_col[c] * direct * dir_ao;
        for (int i = 0; i < f->npoint; i++) {
            const float *p = f->points + (size_t)i * 7;
            float d[3] = {p[0] - w[0], p[1] - w[1], p[2] - w[2]};
            float dist = sqrtf(dot3(d, d));
            if (dist >= p[6]) continue;
            float att = 1 - dist / p[6];
            att *= att;
            float nd = dist > 1e-6f ? dot3(n, d) / dist : 1;
            float facing = clampf(nd * 0.7f + 0.3f, 0, 1);
            for (int c = 0; c < 3; c++) light[c] += p[3 + c] * att * facing * dir_ao;
        }
        float h[3] = {f->sun[0] + view[0], f->sun[1] + view[1], f->sun[2] + view[2]};
        norm3(h);
        float s = fmaxf(0, dot3(n, h));
        s *= s; s *= s; s *= s; s *= s; s *= s;           /* to the 32nd power */
        float spec = s * m[5] * lit * 255.0f;
        float edge = 1 - fmaxf(0, dot3(n, view));
        float rim = edge * edge * edge * 0.10f;
        for (int c = 0; c < 3; c++)
            col[c] = alb[c] * (light[c] + emit) + spec + rim * f->sky_col[c] * 255.0f * occlusion;
    }
    if (f->fog_end > f->fog_start) {
        float k = clampf((z - f->fog_start) / (f->fog_end - f->fog_start), 0, 1);
        for (int c = 0; c < 3; c++) col[c] += (f->fog_col[c] - col[c]) * k;
    }
    for (int c = 0; c < 3; c++) {
        float v = col[c];
        if (v > 232) v = 232 + 23 * (1 - expf(-(v - 232) / 60.0f));   /* gentle highlight roll-off */
        out[c] = v;
    }
}

static inline float noise(int x, int y) {
    float v = 52.9829189f * fmodf(0.06711056f * x + 0.00583715f * y, 1.0f);
    return v - floorf(v);
}

/* ambient occlusion at half the output resolution */
static void occlusion_pass(const Frame *f, int W, int H, int ss, int aw, int ah) {
    int VW = W * ss, step = 2 * ss;
    float foc = f->focal * ss, cx = W * ss * 0.5f, cy = H * ss * 0.5f;
    for (int j = 0; j < ah; j++) {
        for (int i = 0; i < aw; i++) {
            int sx = i * step + ss, sy = j * step + ss;
            size_t o = (size_t)sy * VW + sx;
            if (ids[o] < 0) { ao[j * aw + i] = 1; aoz[j * aw + i] = 1e9f; continue; }
            float z = 1.0f / zis[o];
            const Tri *t = &tris[ids[o]];
            float px = sx + 0.5f, py = sy + 0.5f;
            float wn[3] = {(t->p[4][0] * px + t->p[4][1] * py + t->p[4][2]) * z,
                           (t->p[5][0] * px + t->p[5][1] * py + t->p[5][2]) * z,
                           (t->p[6][0] * px + t->p[6][1] * py + t->p[6][2]) * z};
            norm3(wn);
            float n[3] = {dot3(wn, f->cam), dot3(wn, f->cam + 3), dot3(wn, f->cam + 6)};
            float p[3] = {(px - cx) * z / foc, -(py - cy) * z / foc, z};
            /* view space has +z away from the camera, so a visible surface has n.z < 0 */
            if (dot3(n, p) > 0) { n[0] = -n[0]; n[1] = -n[1]; n[2] = -n[2]; }
            float radius = clampf(f->ao_radius * foc / z, 6, 150);
            float angle = noise(i, j) * 6.2831853f, occ = 0, R2 = f->ao_radius * f->ao_radius;
            for (int k = 0; k < 10; k++) {
                float r = radius * (k + 0.6f) / 10.0f, a = angle + k * 2.3999632f;
                int qx = sx + (int)(cosf(a) * r), qy = sy + (int)(sinf(a) * r);
                if (qx < 0 || qy < 0 || qx >= VW || qy >= H * ss) continue;
                size_t q = (size_t)qy * VW + qx;
                if (ids[q] < 0) continue;
                float qz = 1.0f / zis[q];
                float d[3] = {(qx + 0.5f - cx) * qz / foc - p[0], -(qy + 0.5f - cy) * qz / foc - p[1], qz - p[2]};
                float len2 = dot3(d, d);
                if (len2 < 1e-6f || len2 > R2 * 2.5f) continue;
                float c = dot3(n, d) / sqrtf(len2) - 0.12f;
                if (c > 0) occ += c / (1 + len2 / R2);
            }
            ao[j * aw + i] = clampf(1 - f->ao_strength * occ / 10.0f * 2.2f, 0.35f, 1);
            aoz[j * aw + i] = z;
        }
    }
    /* blur, without bleeding across depth edges */
    for (int j = 0; j < ah; j++) {
        for (int i = 0; i < aw; i++) {
            float z = aoz[j * aw + i], sum = 0, weight = 0;
            for (int dy = -2; dy <= 1; dy++)
                for (int dx = -2; dx <= 1; dx++) {
                    int x = i + dx, y = j + dy;
                    if (x < 0 || y < 0 || x >= aw || y >= ah) continue;
                    if (fabsf(aoz[y * aw + x] - z) > 0.6f) continue;
                    sum += ao[y * aw + x]; weight += 1;
                }
            ao2[j * aw + i] = weight > 0 ? sum / weight : ao[j * aw + i];
        }
    }
}

void render(const Frame *f, int W, int H, int ss, const uint8_t *bg, uint8_t *out) {
    int VW = W * ss, VH = H * ss;
    if (VW * VH > vis_cap) {
        vis_cap = VW * VH;
        ids = realloc(ids, sizeof(int32_t) * vis_cap);
        zis = realloc(zis, sizeof(float) * vis_cap);
    }
    if (f->ntri * 2 + 16 > tris_cap) {
        tris_cap = f->ntri * 2 + 1024;
        tris = realloc(tris, sizeof(Tri) * tris_cap);
    }
    int aw = W / 2, ah = H / 2;
    if (aw * ah > ao_cap) {
        ao_cap = aw * ah;
        ao = realloc(ao, sizeof(float) * ao_cap);
        aoz = realloc(aoz, sizeof(float) * ao_cap);
        ao2 = realloc(ao2, sizeof(float) * ao_cap);
    }
    if (!smap) smap = malloc(sizeof(float) * SM * SM);
    for (int i = 0; i < VW * VH; i++) { ids[i] = -1; zis[i] = 0; }
    for (int i = 0; i < SM * SM; i++) smap[i] = -1e9f;

    LightBasis lb;
    memcpy(lb.l, f->sun, sizeof lb.l);
    float up[3] = {0, 1, 0};
    if (fabsf(lb.l[1]) > 0.98f) { up[1] = 0; up[2] = 1; }
    lb.u[0] = up[1] * lb.l[2] - up[2] * lb.l[1];
    lb.u[1] = up[2] * lb.l[0] - up[0] * lb.l[2];
    lb.u[2] = up[0] * lb.l[1] - up[1] * lb.l[0];
    norm3(lb.u);
    lb.v[0] = lb.l[1] * lb.u[2] - lb.l[2] * lb.u[1];
    lb.v[1] = lb.l[2] * lb.u[0] - lb.l[0] * lb.u[2];
    lb.v[2] = lb.l[0] * lb.u[1] - lb.l[1] * lb.u[0];

    const float *cam = f->cam;
    float foc = f->focal * ss, cx = VW * 0.5f, cy = VH * 0.5f;
    int ntri = 0;
    for (int i = 0; i < f->ntri; i++) {
        const float *v = f->verts + (size_t)i * 24;
        int32_t mat = f->tri_mat[i];
        const float *m = f->mats + (size_t)mat * 8;
        Vtx in[3];
        float mid[3] = {0, 0, 0}, nn[3] = {0, 0, 0};
        for (int k = 0; k < 3; k++) {
            const float *p = v + k * 8;
            memcpy(in[k].w, p, sizeof(float) * 3);
            memcpy(in[k].n, p + 3, sizeof(float) * 3);
            memcpy(in[k].uv, p + 6, sizeof(float) * 2);
            float d[3] = {p[0] - cam[9], p[1] - cam[10], p[2] - cam[11]};
            in[k].v[0] = dot3(d, cam); in[k].v[1] = dot3(d, cam + 3); in[k].v[2] = dot3(d, cam + 6);
            for (int c = 0; c < 3; c++) { mid[c] += d[c] / 3; nn[c] += p[3 + c] / 3; }
        }
        if (m[6] > 0.5f) {
            float s[3][3];
            for (int k = 0; k < 3; k++) {
                float o[3] = {in[k].w[0] - f->shadow_center[0], in[k].w[1] - f->shadow_center[1],
                              in[k].w[2] - f->shadow_center[2]};
                float scale = 0.5f * SM / f->shadow_radius;
                s[k][0] = dot3(o, lb.u) * scale + SM * 0.5f; s[k][1] = dot3(o, lb.v) * scale + SM * 0.5f;
                s[k][2] = dot3(o, lb.l);
            }
            shadow_tri(s[0], s[1], s[2]);
        }
        float ml = sqrtf(dot3(mid, mid));
        if (dot3(nn, mid) > 0.45f * ml) continue;        /* clearly facing away */

        /* clip against the near plane */
        Vtx poly[4];
        int count = 0;
        for (int k = 0; k < 3; k++) {
            const Vtx *a = &in[k], *b = &in[(k + 1) % 3];
            int ina = a->v[2] >= f->near_z, inb = b->v[2] >= f->near_z;
            if (ina) poly[count++] = *a;
            if (ina != inb) {
                float t = (f->near_z - a->v[2]) / (b->v[2] - a->v[2]);
                Vtx c;
                const float *pa = (const float *)a, *pb = (const float *)b;
                float *pc = (float *)&c;
                for (int q = 0; q < 11; q++) pc[q] = pa[q] + (pb[q] - pa[q]) * t;
                poly[count++] = c;
            }
        }
        for (int k = 1; k + 1 < count; k++) {
            const Vtx *tri[3] = {&poly[0], &poly[k], &poly[k + 1]};
            float sx[3], sy[3], attr[3][PLANES];
            for (int q = 0; q < 3; q++) {
                float zi = 1.0f / tri[q]->v[2];
                sx[q] = cx + foc * tri[q]->v[0] * zi;
                sy[q] = cy - foc * tri[q]->v[1] * zi;
                attr[q][0] = zi;
                for (int c = 0; c < 3; c++) { attr[q][1 + c] = tri[q]->w[c] * zi; attr[q][4 + c] = tri[q]->n[c] * zi; }
                attr[q][7] = tri[q]->uv[0] * zi; attr[q][8] = tri[q]->uv[1] * zi;
            }
            raster_tri(VW, VH, sx, sy, attr, mat, &ntri);
        }
    }

    occlusion_pass(f, W, H, ss, aw, ah);

    for (int y = 0; y < H; y++) {
        for (int x = 0; x < W; x++) {
            int32_t seen[16];
            float sumx[16], sumy[16];
            int count[16], n = 0;
            for (int j = 0; j < ss; j++)
                for (int i = 0; i < ss; i++) {
                    int32_t id = ids[(size_t)(y * ss + j) * VW + x * ss + i];
                    int k = 0;
                    for (; k < n; k++) {
                        if (seen[k] == id) break;
                        if (id >= 0 && seen[k] >= 0 && tris[seen[k]].mat == tris[id].mat) {
                            /* neighbouring triangles of one smooth surface are shaded once */
                            const Tri *a = &tris[seen[k]], *b = &tris[id];
                            float px = x * ss + i + 0.5f, py = y * ss + j + 0.5f;
                            float za = a->p[0][0] * px + a->p[0][1] * py + a->p[0][2];
                            float zb = b->p[0][0] * px + b->p[0][1] * py + b->p[0][2];
                            float na[3], nb[3];
                            for (int c = 0; c < 3; c++) {
                                na[c] = a->p[4 + c][0] * px + a->p[4 + c][1] * py + a->p[4 + c][2];
                                nb[c] = b->p[4 + c][0] * px + b->p[4 + c][1] * py + b->p[4 + c][2];
                            }
                            norm3(na); norm3(nb);
                            if (fabsf(za - zb) < 0.004f * zb && dot3(na, nb) > 0.96f) break;
                        }
                    }
                    if (k == n) { seen[n] = id; sumx[n] = sumy[n] = 0; count[n] = 0; n++; }
                    sumx[k] += x * ss + i + 0.5f; sumy[k] += y * ss + j + 0.5f; count[k]++;
                }
            /* bilinear lookup of the half-resolution occlusion */
            float ax = clampf(x * 0.5f - 0.25f, 0, aw - 1.001f), ay = clampf(y * 0.5f - 0.25f, 0, ah - 1.001f);
            int ix = (int)ax, iy = (int)ay;
            float fx = ax - ix, fy = ay - iy;
            float occ = (ao2[iy * aw + ix] * (1 - fx) + ao2[iy * aw + ix + 1] * fx) * (1 - fy) +
                        (ao2[(iy + 1) * aw + ix] * (1 - fx) + ao2[(iy + 1) * aw + ix + 1] * fx) * fy;
            float acc[3] = {0, 0, 0};
            const uint8_t *back = bg + ((size_t)y * W + x) * 3;
            for (int k = 0; k < n; k++) {
                float c[3];
                if (seen[k] < 0) { c[0] = back[0]; c[1] = back[1]; c[2] = back[2]; }
                else shade(f, &lb, &tris[seen[k]], sumx[k] / count[k], sumy[k] / count[k], occ, c);
                for (int q = 0; q < 3; q++) acc[q] += c[q] * count[k];
            }
            uint8_t *o = out + ((size_t)y * W + x) * 3;
            for (int q = 0; q < 3; q++) o[q] = (uint8_t)clampf(acc[q] / (ss * ss) + 0.5f, 0, 255);
        }
    }

    for (int s = 0; s < f->nsprite; s++) {
        const float *p = f->sprites + (size_t)s * 10;
        float d[3] = {p[0] - cam[9], p[1] - cam[10], p[2] - cam[11]};
        float vx = dot3(d, cam), vy = dot3(d, cam + 3), vz = dot3(d, cam + 6);
        if (vz < f->near_z) continue;
        float px = W * 0.5f + f->focal * vx / vz, py = H * 0.5f - f->focal * vy / vz, r = f->focal * p[3] / vz;
        if (r < 0.3f) continue;
        int x0 = (int)fmaxf(0, floorf(px - r - 1)), x1 = (int)fminf(W - 1, ceilf(px + r + 1));
        int y0 = (int)fmaxf(0, floorf(py - r - 1)), y1 = (int)fminf(H - 1, ceilf(py + r + 1));
        int additive = p[8] > 0.5f, hard = p[9] > 0.5f;
        for (int y = y0; y <= y1; y++) {
            for (int x = x0; x <= x1; x++) {
                float dx = x + 0.5f - px, dy = y + 0.5f - py, dist = sqrtf(dx * dx + dy * dy);
                if (dist > r + 0.5f) continue;
                float zi = zis[(size_t)(y * ss) * VW + x * ss];
                float fade = 1;
                if (zi > 0) {
                    float gap = 1.0f / zi - (vz - p[3]);
                    fade = clampf(gap / (2 * p[3] + 1e-3f), 0, 1);
                    if (hard) fade = (1.0f / zi > vz) ? 1 : 0;
                }
                float k = dist / r;
                float fall = hard ? clampf(r - dist + 0.5f, 0, 1) : (1 - k * k) * (1 - k * k);
                if (k > 1 && !hard) continue;
                float alpha = clampf(p[7] * fall * fade, 0, 1);
                uint8_t *o = out + ((size_t)y * W + x) * 3;
                for (int c = 0; c < 3; c++) {
                    float v = additive ? o[c] + p[4 + c] * alpha : o[c] * (1 - alpha) + p[4 + c] * alpha;
                    o[c] = (uint8_t)clampf(v, 0, 255);
                }
            }
        }
    }
}
