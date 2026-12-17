'use strict';

// Axonometric wayfinding graphic. Diagram coordinates are illustrative, not measured distances.
function yard(active) {
  const a = '#fff018',
    pale = '#d3dadd',
    ink = '#161a1d';
  const xy = ([x, y, z = 0]) =>
    [(252 + x * 1.04 - y * 0.91).toFixed(1), (100 + x * 0.4 + y * 0.55 - z).toFixed(1)].join(',');
  const poly = (points, fill, stroke = '#6f7779', width = 0.85) =>
    `<polygon points="${points.map(xy).join(' ')}" fill="${fill}" stroke="${stroke}" stroke-width="${width}" stroke-linejoin="round"/>`;
  const line = (points, color = '#687176', width = 0.85, dash = '') =>
    `<polyline points="${points.map(xy).join(' ')}" fill="none" stroke="${color}" stroke-width="${width}" ${dash ? `stroke-dasharray="${dash}"` : ''}/>`;
  function slab(x, y, z, w, d, fill, stroke) {
    return poly(
      [
        [x, y, z],
        [x + w, y, z],
        [x + w, y + d, z],
        [x, y + d, z],
      ],
      fill,
      stroke,
    );
  }
  function block(x, y, z, w, d, h, top, front = '#353d42', side = '#222930', stroke = '#555e61') {
    const t = z + h;
    return (
      poly(
        [
          [x, y + d, z],
          [x + w, y + d, z],
          [x + w, y + d, t],
          [x, y + d, t],
        ],
        front,
        stroke,
      ) +
      poly(
        [
          [x + w, y, z],
          [x + w, y + d, z],
          [x + w, y + d, t],
          [x + w, y, t],
        ],
        side,
        stroke,
      ) +
      slab(x, y, t, w, d, top, stroke)
    );
  }
  function repeat(n, fn) {
    return Array.from({ length: n }, (_, i) => fn(i)).join('');
  }
  const focus = (key, base) => (active === key ? a : base);
  function truck(x, y, key) {
    const paint = focus(key, '#d4d8da');
    return (
      slab(x + 4, y + 1, 0, 23, 65, '#15191c', 'none') +
      block(x, y, 3, 20, 43, 17, '#fbfcfa', '#a2a9ad', '#697277', pale) +
      repeat(9, (i) =>
        line(
          [
            [x + 20, y + 2 + i * 4.6, 5],
            [x + 20, y + 2 + i * 4.6, 18],
          ],
          '#889399',
          0.8,
        ),
      ) +
      (key === active
        ? slab(x + 2, y + 7, 20, 16, 5, a, 'none') + slab(x + 2, y + 15, 20, 16, 5, a, 'none')
        : '') +
      block(x + 1, y + 45, 3, 18, 14, 13, paint, paint, '#52534c', '#d3d7d6') +
      poly(
        [
          [x + 2, y + 59, 9],
          [x + 18, y + 59, 9],
          [x + 18, y + 59, 14],
          [x + 2, y + 59, 14],
        ],
        '#20252a',
        ink,
      ) +
      line(
        [
          [x + 4, y + 59, 5],
          [x + 16, y + 59, 5],
        ],
        ink,
        2,
      ) +
      [6, 12, 37, 49, 55]
        .map(
          (z) =>
            `<ellipse cx="${Number(xy([x + 20, y + z, 3]).split(',')[0])}" cy="${Number(xy([x + 20, y + z, 3]).split(',')[1])}" rx="2.7" ry="3.6" fill="#171c20" stroke="#808689" stroke-width=".7"/>`,
        )
        .join('')
    );
  }
  // Show the storage aisles through the roof on the Stock page.
  function aisles() {
    return (
      block(37, 30, 0, 218, 114, 49, '#40464b', '#444b51', '#272d32') +
      block(37, 30, 49, 218, 3, 41, '#c2cbcf', '#737e83', '#4b5458') +
      block(37, 33, 49, 3, 111, 41, '#dfe3e4', '#9ba4a7', '#6c767b') +
      repeat(10, (i) => block(39 + i * 23, 33, 49, 3, 3, 41, '#f4f6f6', '#a1abb0', '#455157')) +
      slab(40, 37, 49, 215, 107, '#333b3f', '#ebeeef') +
      '<g transform="translate(0 41)">' +
      repeat(3, (row) => {
        const y = 41 + row * 34;
        return (
          block(48, y, 90, 192, 17, 2, '#899397', '#545e65') +
          repeat(10, (col) => {
            const x = 50 + col * 19;
            const highlighted = row === 1 || (col > 6 && row === 2);
            const carton = (z) =>
              block(
                x,
                y + 1,
                z,
                16,
                15,
                9,
                highlighted ? a : '#eef1f1',
                highlighted ? '#eac919' : '#a4afb5',
                highlighted ? '#c8a800' : '#758189',
                '#2c3134',
              ) + slab(x + 6, y + 1, z + 9, 3, 15, highlighted ? '#fffab7' : '#cdd4d7', 'none');
            return (
              carton(92) +
              carton(102) +
              block(x - 2, y + 16, 90, 2, 2, 23, '#e8eaea', '#d8dddf', '#879094')
            );
          }) +
          line(
            [
              [48, y + 18, 102],
              [240, y + 18, 102],
            ],
            '#dfe3e3',
            1.6,
          ) +
          line(
            [
              [48, y + 18, 112],
              [240, y + 18, 112],
            ],
            '#dfe3e3',
            1.6,
          ) +
          line(
            [
              [44, y + 24, 90],
              [245, y + 24, 90],
            ],
            '#e9eced',
            1,
            '7 4',
          )
        );
      }) +
      '</g>' +
      block(252, 33, 49, 3, 111, 12, '#e3e9ed', '#bbc1c4', '#41474c') +
      line(
        [
          [255, 144, 90],
          [255, 30, 90],
        ],
        '#636c70',
        1.2,
        '4 4',
      ) +
      line(
        [
          [255, 144, 90],
          [255, 144, 61],
        ],
        '#636c70',
        1.2,
        '4 4',
      )
    );
  }
  const scene =
    block(-14, -16, -6, 352, 280, 6, '#adb4b6', '#62686b', '#3d4446') +
    slab(-14, -16, 0, 352, 280, '#acb2b4', '#697379') +
    slab(10, 0, 0, 249, 150, '#949b9e', '#9ca6a8') +
    slab(270, 0, 0, 48, 240, '#91989b', '#62696d') +
    slab(17, 151, 0, 245, 94, '#838a8d', '#787f81') +
    line(
      [
        [-14, 252],
        [310, 252],
        [328, 230],
        [328, -16],
      ],
      '#f8fafb',
      1.2,
      '10 6',
    ) +
    line(
      [
        [279, 240],
        [279, -16],
      ],
      '#eef0ef',
      1,
      '8 5',
    ) +
    repeat(14, (i) =>
      line(
        [
          [274 + i * 4, 198],
          [274 + i * 4, 209],
        ],
        '#e3e5e5',
        1.7,
      ),
    ) +
    repeat(8, (i) =>
      line(
        [
          [54 + i * 28, 150],
          [54 + i * 28, 222],
        ],
        '#e6e9e9',
        0.9,
      ),
    ) +
    repeat(6, (i) =>
      line(
        [
          [4 + i * 43, 235],
          [24 + i * 43, 235],
        ],
        '#ebeeeb',
        1.15,
      ),
    ) +
    poly(
      [
        [37, 30],
        [255, 30],
        [280, 61],
        [280, 165],
        [57, 165],
        [37, 144],
      ],
      '#474c50',
      'none',
    ) +
    (active === 'lots'
      ? aisles()
      : block(37, 30, 0, 218, 114, 86, '#e0e4e5', '#464e54', '#30383d') +
        repeat(53, (i) =>
          line(
            [
              [40 + i * 4, 144, 6],
              [40 + i * 4, 144, 84],
            ],
            '#636d71',
            0.68,
          ),
        ) +
        repeat(26, (i) =>
          line(
            [
              [255, 34 + i * 4, 6],
              [255, 34 + i * 4, 83],
            ],
            '#555e65',
            0.7,
          ),
        ) +
        block(34, 27, 86, 224, 120, 4, '#838e93', '#535b61', '#44494f') +
        slab(38, 31, 90, 216, 112, '#d7dbdb', '#a8aeaf') +
        repeat(26, (i) =>
          line(
            [
              [42 + i * 8.2, 31, 90],
              [42 + i * 8.2, 143, 90],
            ],
            '#f7f8f8',
            0.65,
          ),
        ) +
        repeat(3, (i) =>
          block(53 + i * 66, 40, 90, 43, 8, 3, '#f5f7f7', '#535960', '#596168', '#d0d7d8'),
        ) +
        repeat(2, (i) =>
          repeat(
            4,
            (j) =>
              block(55 + j * 46, 70 + i * 38, 90, 35, 21, 2, '#363d42', '#636969', '#74797a', '#b0b8b8') +
              repeat(4, (k) =>
                line(
                  [
                    [62 + j * 46 + 7 * k, 70 + i * 38, 92],
                    [62 + j * 46 + 7 * k, 91 + i * 38, 92],
                  ],
                  '#939da1',
                  0.65,
                ),
              ) +
              line(
                [
                  [55 + j * 46, 80 + i * 38, 92],
                  [90 + j * 46, 80 + i * 38, 92],
                ],
                '#808e90',
                0.8,
              ),
          ),
        ) +
        block(240, 89, 90, 10, 31, 9, '#adb3b5', '#777f82', '#50585b') +
        line(
          [
            [37, 144, 71],
            [255, 144, 71],
            [255, 30, 71],
          ],
          '#b7bec1',
          1.7,
        ) +
        repeat(3, (i) =>
          block(254, 48 + i * 29, 45, 1, 17, 11, '#929b9c', '#a6abae', '#171e23', '#9aa3a5'),
        ) +
        repeat(3, (i) =>
          line(
            [
              [256, 48 + i * 29, 50],
              [256, 65 + i * 29, 50],
            ],
            '#adbabc',
          ),
        )) +
    block(38, 144, 46, 215, 8, 3, '#767f81', '#bac3c6', '#525f62') +
    repeat(7, (i) => {
      const x = 55 + i * 28,
        open = [1, 4].includes(i),
        rail = focus('board', '#bec5c8');
      return (
        block(x, 144, 0, 23, 2, 35, '#6b7377', '#191f24', '#222930', '#adb6ba') +
        repeat(open ? 2 : 6, (k) =>
          line(
            [
              [x + 2, 146, 32 - k * 4.3],
              [x + 21, 146, 32 - k * 4.3],
            ],
            '#66737a',
            1.8,
          ),
        ) +
        line(
          [
            [x - 1, 147, 0],
            [x - 1, 147, 36],
            [x + 24, 147, 36],
            [x + 24, 147, 0],
          ],
          open ? rail : '#848e93',
          1.7,
        ) +
        slab(x + 1, 146, 0, 21, 7, '#555d60', open ? rail : '#858b8a') +
        line(
          [
            [x + 7, 146, 40],
            [x + 16, 146, 40],
          ],
          open ? rail : pale,
          2,
        )
      );
    }) +
    block(2, 83, 0, 37, 58, 41, '#eaeded', '#475058', '#353f45') +
    block(0, 81, 41, 40, 61, 2, '#bac2c5') +
    block(5, 112, 43, 18, 19, 6, '#bcc2c1') +
    block(3, 141, 15, 34, 1, 9, '#a9b2b6', '#20282c') +
    repeat(5, (i) =>
      line(
        [
          [5 + i * 7, 142, 15],
          [5 + i * 7, 142, 24],
        ],
        '#acb2b4',
        0.9,
      ),
    ) +
    truck(290, 44, 'suppliers') +
    truck(290, 115, 'suppliers') +
    repeat(3, (i) => block(272, 177 + i * 18, 0, 13, 14, 11, '#d8dcde', '#39444d', '#505962')) +
    truck(85, 148, 'board') +
    truck(169, 148, 'board') +
    truck(225, 148, 'board') +
    repeat(2, (i) =>
      repeat(3, (j) =>
        block(21 + 15 * j, 174 + i * 17, 0, 14, 15, 12, '#7c8489', '#4e5459', '#2b353b', '#a2a9ac'),
      ),
    ) +
    repeat(3, (j) =>
      block(21 + 15 * j, 174, 12, 14, 15, 12, '#d8dcde', '#4e5459', '#2b353b', '#b6bbbc'),
    ) +
    line(
      [
        [37, 63, 90],
        [37, 63, 136],
      ],
      focus('weather', ink),
      3,
    ) +
    line(
      [
        [24, 63, 115],
        [50, 63, 115],
      ],
      ink,
      2.5,
    ) +
    line(
      [
        [22, 63, 90],
        [37, 63, 125],
        [52, 63, 90],
      ],
      '#929a9e',
      0.8,
    );
  const labels = [
    ['weather', 'Humidity', [37, 63, 136], 56, 30],
    ['lots', 'Stock', [171, 84, active === 'lots' ? 71 : 92], 435, 65],
    ['board', 'Dispatch', [178, 204, 16], 63, 337],
    ['suppliers', 'Inbound', [299, 153, 21], 463, 323],
  ];
  function tag([page, label, point, x, y]) {
    const [tx, ty] = xy(point).split(',').map(Number),
      left = x < tx;
    const k = left ? x + 92 : x;
    const ring =
      page === active
        ? `<circle cx="${tx}" cy="${ty}" r="10" fill="none" stroke="#1f2224" stroke-width="1.4"/><circle cx="${tx}" cy="${ty}" r="12" fill="none" stroke="#fff018" stroke-width="2"/>`
        : '';
    return `<a class="yardLink ${active === page ? 'here' : ''}" href="#${page}" aria-label="Go to ${label}">
    <path d="M${tx} ${ty} L${tx + (left ? -1 : 1) * Math.min(46, Math.abs(tx - k) - 8)} ${y + 13} H${k}" stroke="currentColor" stroke-width="1.7" fill="none"/>
    ${ring}<path class="locator" d="M${tx} ${ty - 6} l6 6 -6 6 -6 -6z" fill="#fff" stroke="#16191c" stroke-width="2"/>
    <rect x="${x}" y="${y}" width="92" height="26" fill="#1a1c1e" stroke="#191c1e"/>
    <text x="${x + 46}" y="${y + 18}" fill="currentColor" text-anchor="middle">${label.toUpperCase()}</text>
    </a>`;
  }
  return `<svg class="yard" viewBox="-9 0 636 409" role="group" aria-label="Warehouse sections, schematic">
    <defs><pattern id="planGrid" patternUnits="userSpaceOnUse" width="31" height="31" patternTransform="matrix(1.04 .4 -.91 .55 252 100)">
    <path d="M31 0H0V31" stroke="#687177" stroke-opacity=".2" fill="none" stroke-width=".8"/></pattern>
    <radialGradient id="falloff"><stop offset=".56" stop-color="white"/><stop offset="1" stop-color="white" stop-opacity="0"/></radialGradient>
    <mask id="edge"><rect width="100%" height="100%" fill="url(#falloff)"/></mask></defs>
    <g mask="url(#edge)"><rect width="100%" height="100%" fill="url(#planGrid)"/></g>
    <g opacity=".8" mask="url(#edge)">${line(
      [
        [-100, 310],
        [393, 310],
        [393, -90],
      ],
      '#71797b',
      3,
    )}${line(
      [
        [390, 0],
        [-44, 0],
        [-44, 312],
      ],
      '#71797b',
      2,
    )}</g>
    <g class="model">${scene}</g>${labels.map(tag).join('')}</svg>`;
}
