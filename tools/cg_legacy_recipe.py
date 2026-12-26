"""Frozen pre-v2.6 templates for read-only historical receipt verification."""
TASKS = {
    'draft': {'transfer': 'Edit Image 1 in place. Replace only the face and hair using the assigned HD portrait. Keep the source canvas size and framing. Preserve original outfit, accessories, fingers, body, lighting, setting and rendering unchanged. Do not extend the canvas.'},
    'identity': {'portrait': 'Restore only the portrait likeness and hair.'},
    'outfit': {'match': 'Restore only the approved garment cut, fit and accessories.',
               'seams': 'Correct only seams, fasteners and material continuity.'},
    'expand': {'sides': 'Outpaint only. Make a 16:9 horizontal canvas. Keep the full original square centered at exactly full height, with its pixels, lighting, colors, texture, edges, and all figure proportions intact. Only add two equal side panels extending the existing walls, floor and mattress. No zoom, reframing, cropping, new objects or additional figures.'},
    'scene': {'replace': 'Background edit only. Keep exactly the same square aspect and crop. Preserve every detail of the foreground figure, hair, hands, outfit, tag, proportions and rendering. Do not expand or move the camera.', 'match': 'Extend the scenery sideways to 16:9 with the unchanged original frame centered at full height. Replace only the surroundings, fitting planes and light to the existing camera and support points.'},
    'style': {'master': 'Repaint surface technique only, keeping every shape and color identity.',
              'portrait_light': 'Image 1 is the exact 16:9 base. Keep camera, head angle, gaze, serious expression, hair silhouette, anatomy, fingers, clothing, jewelry, seams, mattress quilting and metal walls in place. Use Image 2 alone for facial likeness: match its open soft green eyes, eyelid shape, spacing, short midface, small mouth and soft chin. Use Image 3 solely for light and drawing technique. Lift the face and skin with a broad soft warm-neutral key from upper left and clean peach fill. Clear luminous cheeks, soft rose shadows, no brown or orange cast on skin, no dark eye sockets. Retain the night atmosphere and amber wall light. Match the fine pixel steps, discrete hair highlight clusters and painted tonal transitions of Image 3. Do not copy its smile, costume, bedding or pose.'},
    'pose': {'restore': 'Restore any displaced contours to their exact positions in the composition reference.'},
    'detail': {'hands': 'Correct finger articulation only, preserving original wrist positions, gesture, palm direction and contacts.',
               'edges': 'Repair local edge artifacts without changing shapes.'},
}
TASKS['draft']['departure_expression'] = (
    'Edit the face and hair of Image 1 in place. Keep the exact expression from Image 1: '
    'narrow half-lowered eyelids with green irises, flushed cheeks, lifted inner brows, '
    'parted lips with a small open mouth. No smile. Preserve the partial occlusion of the face. '
    'Use Image 2 only for facial identity and copper-orange hair, never its expression. '
    'Keep the canvas, body, outfit, accessories, background, lighting and rendering unchanged.')
TASKS['style']['departure_materials'] = (
    'Use Image 1 as an exact 16:9 tracing for composition and external contours. Keep both hand gestures, elbows, '
    'head angle, gaze, hair silhouette, high collar, star clasp, tag, seam paths, mattress quilting and wall geometry. '
    'Redraw the internal shapes of light and shadow. Match facial features exclusively to Image 2: gently curved '
    'upper lids, clear green irises, soft cheeks, short midface, small mouth and rounded taper to the chin. '
    'Keep the serious expression. Match Image 3 for skin lighting and illustration technique: pale peach highlights, '
    'clean rose shadows, restrained eye lines and grouped copper hair highlights. Preserve warm night light on the walls. '
    'Sample Image 4 only for material behavior: matte violet-black cloth with broad angular planes following tension, '
    'quilted red fabric with simplified folds and subdued steel panels with sparse wear. No noisy photographic grain, '
    'leather gloss or brown skin tint. Do not import any pose, costume design or facial features from Images 3 or 4.'
)
TASKS['style']['departure_pixels'] = (
    'Re-ink and recolor Image 1 in the precise illustrated pixel style of Image 2. '
    'Register the full 16:9 frame and every outline exactly. Retain the half-lidded green eyes, '
    'flush, mouth shape, fingers, wrist, waist and hip contours, necklace and single star clasp. '
    'Replace smooth airbrush rendering with clearly separated warm cel shade shapes and fine '
    '1-2 pixel colored stair-step edges at native resolution. Bright warm peach skin midtones, '
    'coral shadows, a few clean highlight clusters. Group the copper hair into graphic locks. '
    'Keep the same night lighting. Reduce the lower left steel base to clean dark planes, '
    'carry the red quilt highlights continuously across the frame, simplify rust and remove '
    'streaks, grain and speckles. No edge filter or enlarged pixel blocks. Image 2 supplies '
    'painting technique only. Keep all of Image 1 content and perspective in place.'
)
WARDROBE = {
    'departure_rolled': (
        'Image 1 is the exact canvas. Keep all its exposed abdomen pixels, navel, curved flanks, hip slope '
        'and the complete hand at lower right unchanged. Keep the original face, blush, gaze and lips. '
        'Replace the red top in place with a snug plain black opaque bandeau underlayer, no flap. '
        'The charcoal tactical suit of Image 3 is slipped off the shoulders and gathered in soft narrow '
        'folds at the existing diagonal skirt waistband, just under the same fingertips. Black fitted '
        'fabric below the folds. One silver-blue star on the small ivory collar tab among those folds. '
        'A dog tag hangs at the neck. Remove headpiece, bows, yellow sash, skirt and both wide sleeves. '
        'The upper left mass is fabric: reveal the existing background around the one raised arm. '
        'Continue the lower right forearm smoothly into the existing wrist where the cuff was. '
        'Bare arms, no extra limbs, no gold piping. Keep portrait framing, light, hair and setting.'
    ),
    'departure_folded_tab': 'Local costume paint-over of Image 1. Use the exact skin boundaries as the garment mask over the abdomen: do not reshape the figure. Preserve the inward notch and long shallow diagonal at the left hip, the curved right waist and negative space inside the arm. Keep the current lowered neckline of Image 1 with both shoulders clear. The red top, entire midriff and lower garment become ONE matte charcoal-black tactical bodysuit with no gaps. Keep full opaque chest coverage, with a folded upper edge, a single ivory tab and one blue silver star on the fold. Neck bare except for the thin chain and rectangular tag. Image 3 supplies fabric and hardware color only. Remove the original headpiece, ribbons, sleeve fabric and wrist accessories. The upper left fabric belongs to the costume, no extra arm there. Preserve expression, hair, lighting, hands, silhouette, perspective and background.',
    'departure_drape': 'Image 1 is the exact portrait canvas to edit. Keep all outer contours of the waist, hip and hand on the right perfectly registered. The empty triangular space beside the waist must keep its exact shape. Change only the costume to the charcoal sleeveless one-piece of Image 3 with its neckline opened down to bare shoulders. The existing red upper fold becomes matte black, fully covering the chest. The same fabric continues tightly over the entire waist and hips. Preserve the exact existing waist outline. No skirt or sleeves. One single silver star on the released ivory collar tab resting on the fold, thin cord with a rectangular tag. No extra collar, gold, ribbons, headpiece or cuffs. Retain the existing hand occlusion. Keep the background, face and expression intact.',
    'departure_seams': 'Perform an in-place textile substitution on Image 1. Trace the entire existing outer edge exactly. Recolor the loose red fabric to matte charcoal, preserving each fold and the original shoulder outline. Fill the bare waist inside its EXACT current boundaries with the same continuous dark fabric, joined to the lower garment. Do not tighten, enlarge, smooth or round any contour. This is the partly loosened black tactical one-piece from Image 3. One open ivory collar tab with a silver star, small metal identity tag. Remove the hair bows, ribbons, sleeves and gloves. Preserve every existing limb outline and finger. Keep all skin shading outside the garment, hair, face and room unchanged.',
    'departure_open': 'Replace the red costume and all bows, hair ornaments, gloves, wrist cuffs and ribbons with the adult portrait outfit from Image 3, partly unfastened. Plain bare arms. Both shoulders free. A folded down edge of near-black matte tactical fabric covers the chest completely and continues over the entire waist to the hips as one uninterrupted opaque bodysuit. Subtle graphite seams only. Open ivory tab with a silver blue star on the fold, small silver dog tag on a thin cord. No gold trim. Preserve both hand silhouettes, forearms, expression and background exactly.',
    'wakeup_lace': 'Costume pass only. Match Image 3, the same sleeveless white floral lace halter nightdress with a narrow lace choker, delicate connected white flower embroidery and soft pale lining. Let its white skirt drape in the exact existing fabric silhouette across the lap. Remove the fantasy costume completely, including animal ears, all fluffy tails, flower hairpin, tattoo, arm sleeves, cords, jewelry and thigh accessories. Human woman with no earrings. Keep the copper hair, face, tiny smile, hand by cheek, arm contours, leg contours, square framing and the candlelit screen unchanged. No new hands.',
    'departure_fold': 'Treat this as an in-place costume edit. Freeze the entire hand cluster in the lower right of Image 1, including the exposed back knuckles of the farther hand ABOVE the nearer fist. Do not combine them. Keep the exact slim forearms and elbows where they are. Remove sleeves without altering the arms or hands. Keep the wrist creases at the original cuff boundaries. No gloves or bracelets. Change only the dark ribbed top and plaid skirt to a continuous matte charcoal tactical bodysuit with a folded-down neckline, both shoulders free, opaque chest coverage, high leg openings and dark thigh high stockings. The released ivory tab and silver star with blue center lie on the fold. Thin cord with a small rectangular tag. Preserve the original face, hair, gesture, furniture, lighting and crop.',
    'departure_loosened': 'Image 3 identifies the same sleeveless near-black tactical one-piece, now partly taken off. Keep the current off-shoulder draped silhouette across the upper chest with complete opaque coverage. Gather the released matte charcoal fabric into a folded edge, its small unfastened ivory collar tab with silver blue star visible on the fold. A thin cord and small rectangular silver tag at the collarbone. Bare arms, no sleeves. Replace skirt with continuous fitted waist, high leg openings and dark thigh-high stockings. No grid pattern or gold trim. Preserve both clasped hands exactly, all body contours, face, light and room.',
    'reference': 'Use the designated costume reference for clothing and proportions only.',
    'departure': 'Matte charcoal sleeveless tactical one-piece, continuous opaque waist, high-cut leg openings, separate dark sheer thigh highs. Ivory collar with silver star and blue inset. Separate plain rectangular tag hanging freely on its cord. Short natural nails without decorations. No earrings, gold piping or zipper. Keep the entire current canvas, face, hair, background and light unchanged.',
    'jacket': 'Sleeveless aubergine leather jumpsuit with blue side panels, fine gold chain, no earrings.',
}
TASKS['expand']['portrait_sides'] = ('Extend only to left and right. Preserve the entire vertical Image 1 at full height, '
    'exactly centered in a 16:9 landscape frame. Match the unchanged center pixel for pixel. '
    'Continue only the existing metal walls and bedding on both sides. No zoom, new figure or new limbs.')
PLACES = {
    'departure_portrait_mat': 'Replace every background pixel, including patchy flat areas near the arms, hair and hips. A dim pawnshop interior at night. Dark red quilted mattress along the bottom, worn riveted steel wall panels rising behind, warm side light. Use the last image only for the dark red upholstery and steel palette. No other people, ribbons, paper, sky, window, beams or text. Keep Image 1 foreground perfectly registered. Preserve the waist and hand outlines exactly.',
    'wakeup_morning': 'Match the small bedroom in the last reference. Replace candles, screens and yellow cushions with a low brown headboard, ivory pillows and soft white bedding compressed around the figure in the same bed perspective. Pale lilac grey shadows in white bedding, clear early morning light from screen right, gentle warm patches on the plain wall. Keep the person, all finger positions, white lace halter and copper hair intact. No new people, props, lamps or lettering.',
    'departure_night': 'Preserve the tilted camera exactly. Replace the blue chair and bright windows with the dark red quilted floor mattress and two close, worn riveted metal walls meeting in a corner, as in the last image. She sits on the mattress leaning against a matching red cushion. No furniture, windows or daylight. Warm light from upper left, quiet night mood. Do not copy the other pose or outfit. Retain the exact position of her face, hair, hands, clothing folds and legs.',
    'corner_mat': 'Use the last reference ONLY for the dark rust-red quilted mattress material and warm worn metal palette. Ignore its person and camera. Replace the office partitions in place with two perpendicular aged riveted steel pawnshop walls meeting in the same corner behind her. Replace the entire support surface with the thick padded mattress directly on the floor, gently rising behind the elbows and compressed under both elbows and hips. Match the original diagonal perspective. Warm soft lamplight. Remove all office objects and furniture. No desk, counter, shelf, ledges, platforms or writing.',
    'deep_counter': 'Keep the figure precisely at its current coordinates within the CENTER square, not zoomed in. Top of hair at 13 percent of image height, left and right raised hands at 24 and 38 percent of height, elbows at 49 and 64 percent. Preserve the original angled overhead view and the original desk plane. Resurface the desk as a deep, continuous worn steel pawnshop worktop extending UNDER the hips and thighs to the bottom edge. No front edge behind the hips. Keep the raised elbow supported by a small shelf. Replace cubicle boards with aged metal shop panels and shutter in matching perspective. Warm lamplight. Remove office supplies.',
    'reference': 'Match the location reference without borrowing its camera or people.',
    'counter': 'Narrow worn steel pawnshop counter, closed shutter, warm amber wall lamp, no office items. Replace the partitions with worn shop walls. Keep both elbows physically supported by the counter or its raised side ledge. Copy the central square from the base at full height without scaling the character separately. Extend to left and right equally.',
    'mat': 'Rust red quilted mat on a worn steel pawnshop floor, warm lamplight.',
}


def compile_lines(spec, dual):
    tasks = spec['tasks']
    if tasks == {'style':'wakeup_head_local'}:
        return ['Redraw Image 1 as a square head portrait of the adult woman in Image 2. Reproduce her complete head as one unit from Image 2: exact soft expression, face shape, side part, sweeping bangs, temple braids, crown and face-framing locks. No earrings. Use the head angle of Image 1, its original crown height, chin position and neck, and preserve the exact hand in front of her cheek. Keep the hair at the bottom corners and the background fixed. Match the fine colored pixel art technique of Image 3 only, ignore its character and angle. No text.']
    if tasks == {'style':'wakeup_head'}:
        return ['Edit the entire head in Image 1 as a single integrated unit. Replace it with the exact adult character head in Image 2, the sole identity and expression source. Reproduce her full cranial silhouette, off-centre part, broad side-swept fringe crossing the brow, temple braids and cheek-framing locks together with her cheek and jaw outline and characteristic gentle smile. Keep the natural spacing of all her features from the portrait. Do not reuse the old face or paste individual features. No earrings.',
                'Fit this head to the existing head angle, crown height and neck attachment in Image 1. Keep the exact foreground hand, fingers overlapping cheek and lower lip, and join the side locks seamlessly into the existing long waves. Keep every detail outside the head unchanged: body, clothing, bed, diagonal sunlight and entire widescreen framing. Use Image 3 only for fine warm pixel brushwork at the scale of Image 1. One adult woman, no text.']
    if tasks in ({'style':'wakeup_closeup'}, {'style':'wakeup_soft_crop'}):
        return ['Edit Image 1 only within the adult woman’s face. Image 2 is a close-up of her exact approved face. Transfer that entire likeness and expression faithfully as one unit, adapting the angle to the head in Image 1. Preserve the distinctive relationship of her gaze, brows, cheeks and gentle smile from Image 2. Do not average with the existing facial features. Keep the foreground fingers exactly where they overlap the cheek and corner of the mouth.',
                'Use Image 3 only for the fine warm pixel illustration technique. Keep the existing framing, head size, hairline, copper waves, hands, clothing, posture, bedding, lighting and all other pixels of Image 1 intact. One adult woman, no text.']
    if tasks == {'style':'wakeup_portrait'}:
        return ['Replace the face in Image 1 with the exact face of the adult woman in Image 2. Reproduce the portrait as a whole, including her characteristic expression and smile. Adapt it only to the existing head angle and perspective of Image 1. Image 2 alone defines her likeness. Do not blend the faces or redesign her.',
                'Use Image 3 only for the fine pixel illustration technique on the new face. Keep the foreground fingers exactly in front of the cheek and lip as in Image 1. Preserve everything outside the face unchanged, including hair, hands, lace, posture, bedding, light and full 16:9 frame.']
    if tasks == {'style':'wakeup_face'}:
        return ['Local face edit to Image 1 only. Redraw the eyes, brows, nose, cheek and chin line and smile inside the existing hairline of the same adult woman. Use Image 2 as sole identity reference, matching the shape, spacing and proportions of her features at the exact head tilt in Image 1. Open both eyes visibly more, with rounded clear sage green irises, little highlights, gently arched upper lids and relaxed soft brows. Shorten the midface, soften the cheek curve and round the pointed chin. A small tender just-awake smile, looking warmly at the viewer. No squint or long eyeliner wings.',
                'Match Image 1 rendering and the fine pixel illustration style of Image 3. Image 3 supplies only the gentle morning expression, peach cheek lighting, delicate blush and fine warm pixel brushwork on the face. Do not transfer its pose. Preserve the finger touching the corner of her mouth exactly, including its overlap with her cheek. Freeze everything outside her face: copper bangs, hair highlights, head position, hands, arms, lace edges, shoulders, knee, bed, light and 16:9 crop. No accessories.']
    if tasks == {'style':'wakeup_pixels'}:
        return ['Repaint only the surface rendering of Image 1, a widescreen visual novel illustration of an adult woman. Preserve the exact close crop, head size, expression, green eyes, finger shapes against her cheek and lip, wrists, shoulder and knee silhouettes, lace design, bed and diagonal morning light. No zoom, extensions, lettering or new details.',
                'Image 2 is the same scene’s rendering master. Match its visible fine pixel scale across the whole frame. Draw thin warm russet stepped contours, compact broken clusters of amber highlights across broad copper hair locks, soft peach skin planes with muted rose shadows and tiny blush strokes. Reproduce the master’s delicate ivory embroidered pixel clusters and pale lilac grey stepped pillow folds. Keep background contrast low. Avoid heavy dark borders, glossy gradients, uniform noise or a coarse mosaic filter. Do not import the reclining pose or change facial features.']
    if tasks == {'detail':'departure_head'}:
        return ['Edit Image 1 locally inside the head only. Retain its exact wide frame and every detail outside the head. Correct the adult woman’s awkward profile as she looks back over her right shoulder at the viewer. Rotate the face just a few degrees toward the viewer, still nearly profile facing screen right. Lift the chin a hair clear of the shoulder without tilting her gaze upward. Natural jaw connection to the existing neck. Match Image 2 for her soft olive green eye shape, round cheek and short delicate chin. Keep the far eye mostly hidden by foreshortening and bangs. Tiny closed wistful smile set inside the cheek, not touching the outline. Keep the small glint of moisture at her lashes. Preserve skull size, cropped crown, copper bangs, braid, waves, bare ear, existing fine warm brown line texture and amber and cool rim lighting. No change to neck, chain, shoulder silhouette, back, jacket folds, arms, environment, lighting, palette or camera.']
    if tasks == {'detail':'restore_seated_contour'}:
        return ['Local anatomical correction of Image 1. Keep the same adult woman and original square frame. Edit only the seated lower body behind and below the forearms. Trace the waist-to-hip transition, the near and far thigh contours and where they leave the right and bottom edges from Image 3 at the same scale. Image 2 confirms the camera and seated perspective. Preserve the visible length and taper of the nearer thigh as it goes diagonally toward the lower right, and the distinct upper outline of the farther thigh. Let the pelvis rest naturally on the same cushion. Preserve the dark one-piece and thigh-high stockings from Image 1, fitting their existing edges to the corrected contours without a pinched band. Do not copy the skirt or sleeves. Lock the overlapping hands, knuckles, wrists and both arms in the foreground. Keep the entire upper body, face, hair, expression, collar fold, star, pendant, chair, background, colors, linework and lighting identical to Image 1. No new elements or reframing.']
    if tasks == {'detail':'restore_grip'}:
        return ['Perform a surgical local edit of Image 1 only in the small lower-right hand area. Use the exact hands from Image 3 at their same coordinates and size. Image 2 confirms the gesture. The farther bare wrist ends in a distinct loosely curled hand with a row of knuckles clearly visible above the nearer hand. The nearer hand rests across it, with the thumb and bent fingers exactly as Image 3. Keep the two wrists separate and attach each to its own bare forearm. Match the skin tone and linework of Image 1. Do not copy cuffs, sleeves, clothing, nails accessories or background from either reference. Preserve the entire remainder of Image 1 exactly: same adult character, expression, hair, clothing, pendant, arms, legs, chair, lighting and square crop. No other edits.']
    if tasks == {'style':'departure_finish'}:
        return ['Finish Image 1 as a hand-pixelled Japanese visual novel illustration of the same adult woman. Preserve its exact landscape framing, anatomy, hands, hair arrangement, costume, clasp and tag, mattress and metal wall layout.',
                'Redraw her face from the portrait in Image 2, adapted to the head tilt in Image 1. Capture the quiet determined look, gentle arch of the upper lids, clear sage irises, softly rounded cheeks, compact midface and delicate mouth. Keep the upward gaze. A tiny nose glint, subtle warm blush, soft chin. Avoid sharp eyeliner wings.',
                'Use Image 3 as the sole guide for brushwork and light. Paint at its apparent pixel scale, with fine stepped colored linework, grouped angular copper hair glints, luminous peach skin, and quiet rose shadow shapes. Use restrained matte dark cloth folds. Retain the warm night setting. No filter grain, no bold black outlines. Do not transfer any props, outfit or expression from Image 3. No lettering.']
    if tasks == {'style':'face_only'}:
        return ['Local face correction on the adult woman in Image 1. Only edit facial features and the cheek and jaw curve. Image 2 is the sole likeness guide. Fit its softly arched upper lids, eye spacing, clear green irises, short midface, tiny nose mark, small mouth, soft full cheeks and gently tapered chin to the existing head tilt. Preserve the serious gaze. No pointed chin, heavier eyeliner or added makeup. Keep the current skin lighting and fine pixel edges. Leave every other pixel unchanged including hair, ears, neck, clothing, hands, background, framing and 16:9 canvas.']
    if tasks == {'style':'surfaces_only'}:
        return ['Edit only the fabric of the tactical suit, the red mattress and the metal walls in Image 1. Preserve all outlines, garment seams, hardware, quilting and panel geometry exactly. Image 2 supplies only the fine colored pixel steps and grouped tonal shapes. Image 3 supplies only the material response: near-black matte cloth with subtle cool undertones and angular tension folds, red woven padding with simplified soft folds, muted metal with sparse wear. Keep original colors, no purple recolor or leather gloss. Preserve every other pixel including face, skin, hair, hands, pose, lighting and framing. No text.']
    draft = 'draft' in tasks
    lines = ['One character only.' if not dual else
             'Two characters only. First portrait belongs to the left figure, second to the right.']
    lines.append('Preserve the exact same adult character identity from each assigned portrait. No text, no watermark.'
                 if draft or 'identity' in tasks else 'Preserve adult character identity. No text, no watermark.')
    if not draft:
        lines.append('Edit only the requested features of the current frame. Lock all other approved details.')
    lines.append('The composition reference alone fixes silhouette, camera perspective, head tilt, gaze direction, shoulder and hip orientation, both elbows, wrists, palm directions, finger gestures, leg overlap, weight and contact points. Trace these exactly. Fit props, clothes and surroundings to the figure. Never move limbs for props or scenery.'
                 if draft or set(tasks) != {'style'} else 'Lock the current silhouette, expression, hands, contacts and framing.')
    for role in TASKS:
        if role in tasks:
            key = tasks[role]
            if not isinstance(key, str) or key not in TASKS[role]:
                raise ValueError('Unknown preset or free text: '+role)
            if role == 'scene' and spec.get('scene') == 'departure_portrait_mat':
                lines.append('Edit the background only. Keep Image 1 at its original portrait aspect, same framing. Preserve the character, hands, fabric folds, face, hair and lighting.')
            else:
                lines.append(TASKS[role][key])
    if draft or 'identity' in tasks:
        lines.append('Match only the HD portrait for facial proportions, eye spacing, lids, cheek length, chin, mouth and hair. No added makeup, sharper jaw, elongated midface or realistic lip shading.')
    for role, table in [('outfit', WARDROBE), ('scene', PLACES)]:
        if role not in tasks:
            if role in spec:
                raise ValueError('Undeclared task: '+role)
            continue
        key = spec.get(role, 'reference')
        if not isinstance(key, str) or key not in table:
            raise ValueError('Unknown preset: '+role)
        lines.append(table[key])
    if 'style' in tasks:
        lines.append('Use only the rendering master for style: fine colored stepped contours, small grouped hair highlights, three to five related tones per material and quiet midtones. No vector smoothing or grain overlay.')
    return lines



