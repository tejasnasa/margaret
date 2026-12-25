"use client";

import { cn } from "@/lib/utils";

export type PortraitState = "idle" | "listening" | "speaking" | "thinking" | "coach";

interface MargaretPortraitProps {
  state?: PortraitState;
  className?: string;
  title?: string;
}

const STATE_LABEL: Record<PortraitState, string> = {
  idle: "resting",
  listening: "listening",
  speaking: "speaking",
  thinking: "thinking",
  coach: "in coach mode",
};

/**
 * Warm, flat editorial portrait of Margaret: silver bun, round glasses, green
 * cardigan and a rose brooch, framed by the roses she keeps on her windowsill.
 */
export function MargaretPortrait({
  state = "idle",
  className,
  title,
}: MargaretPortraitProps) {
  const id = "margaret-portrait";

  return (
    <svg
      viewBox="0 0 420 480"
      role="img"
      aria-label={
        title ??
        `Illustrated portrait of Margaret, 82, with silver hair in a bun, round glasses and a green cardigan, ${STATE_LABEL[state]}.`
      }
      className={cn("portrait__art select-none", `portrait--${state}`, className)}
    >
      <defs>
        <radialGradient id={`${id}-arch`} cx="46%" cy="30%" r="78%">
          <stop offset="0%" stopColor="#f8eadb" />
          <stop offset="62%" stopColor="#eed7c1" />
          <stop offset="100%" stopColor="#dfc1a7" />
        </radialGradient>
        <linearGradient id={`${id}-cardigan`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#47735f" />
          <stop offset="100%" stopColor="#2a5040" />
        </linearGradient>
        <linearGradient id={`${id}-skin`} x1="0.2" y1="0" x2="0.8" y2="1">
          <stop offset="0%" stopColor="#f5d6b9" />
          <stop offset="100%" stopColor="#e7ba96" />
        </linearGradient>
        <linearGradient id={`${id}-hair`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#e8e4d9" />
          <stop offset="100%" stopColor="#c6c3b7" />
        </linearGradient>
        <clipPath id={`${id}-arch-clip`}>
          <path d="M54 480V218C54 114 124 42 210 42s156 72 156 176v262Z" />
        </clipPath>
      </defs>

      {/* Arched alcove */}
      <path
        d="M54 480V218C54 114 124 42 210 42s156 72 156 176v262Z"
        fill={`url(#${id}-arch)`}
      />
      <g clipPath={`url(#${id}-arch-clip)`}>
        <circle cx="216" cy="206" r="142" fill="#f3d6bb" opacity=".5" />
        <circle cx="216" cy="206" r="112" fill="none" stroke="#c98b6b" strokeOpacity=".24" strokeWidth="1.5" />
        <circle cx="216" cy="206" r="164" fill="none" stroke="#c98b6b" strokeOpacity=".16" strokeWidth="1.5" />

        {/* Left eucalyptus stem */}
        <g stroke="#54745e" strokeWidth="3" strokeLinecap="round" fill="none" opacity=".9">
          <path d="M62 472C76 410 72 340 44 280" />
          <path d="M68 420C42 402 30 374 28 346" />
          <path d="M66 388C88 370 98 344 96 320" />
          <path d="M62 354C36 336 24 312 22 288" />
        </g>
        <g fill="#77917a" opacity=".88">
          <ellipse cx="39" cy="342" rx="15" ry="8" transform="rotate(48 39 342)" />
          <ellipse cx="88" cy="336" rx="15" ry="8" transform="rotate(-38 88 336)" />
          <ellipse cx="35" cy="295" rx="14" ry="7" transform="rotate(40 35 295)" />
          <ellipse cx="75" cy="390" rx="16" ry="8" transform="rotate(-44 75 390)" />
          <ellipse cx="55" cy="432" rx="15" ry="7" transform="rotate(36 55 432)" />
        </g>

        {/* Right rose stems */}
        <g stroke="#4e6e58" strokeWidth="3" strokeLinecap="round" fill="none" opacity=".9">
          <path d="M360 472C356 408 364 348 384 298" />
          <path d="M362 420C386 402 398 374 402 344" />
          <path d="M360 390C340 374 328 350 330 324" />
        </g>
        <g fill="#6d8c74" opacity=".9">
          <ellipse cx="388" cy="390" rx="16" ry="8" transform="rotate(-42 388 390)" />
          <ellipse cx="345" cy="364" rx="15" ry="8" transform="rotate(48 345 364)" />
          <ellipse cx="371" cy="340" rx="15" ry="7" transform="rotate(-56 371 340)" />
          <ellipse cx="352" cy="434" rx="16" ry="8" transform="rotate(42 352 434)" />
        </g>

        {/* Roses on the sill */}
        <g transform="translate(52 254)">
          <circle r="25" fill="#b45f3f" />
          <path d="M-10-4c2-15 20-17 26-3 4 11-5 21-16 18-8-2-10-11-4-15 5-3 11 0 11 5" fill="none" stroke="#f0c6b0" strokeWidth="3" strokeLinecap="round" />
          <path d="M-21-9c-7 3-9 10-5 16" fill="none" stroke="#7f3d25" strokeWidth="3" strokeLinecap="round" opacity=".7" />
          <circle cx="22" cy="-14" r="12" fill="#c77856" />
          <path d="M15-15c2-6 11-7 14-1" fill="none" stroke="#f4d3c0" strokeWidth="2.4" strokeLinecap="round" />
        </g>
        <g transform="translate(372 306)">
          <circle r="27" fill="#a95438" />
          <path d="M-11-4c2-16 22-18 28-3 4 12-6 23-18 19-9-2-10-12-4-16 5-4 12 0 12 5" fill="none" stroke="#f0c6b0" strokeWidth="3" strokeLinecap="round" />
          <circle cx="17" cy="19" r="12" fill="#c77856" />
          <path d="M11 18c2-6 10-7 13-1" fill="none" stroke="#f4d3c0" strokeWidth="2.4" strokeLinecap="round" />
        </g>

        {/* Shoulders and cardigan */}
        <path
          d="M64 480C76 408 122 364 182 344L210 408L238 344C298 364 344 408 356 480Z"
          fill={`url(#${id}-cardigan)`}
        />
        <path
          d="M104 480C110 420 140 382 178 358"
          fill="none"
          stroke="#183a2c"
          strokeOpacity=".35"
          strokeWidth="3"
          strokeLinecap="round"
        />
        <path
          d="M316 480C310 420 280 382 242 358"
          fill="none"
          stroke="#183a2c"
          strokeOpacity=".35"
          strokeWidth="3"
          strokeLinecap="round"
        />
        <g stroke="#2a5040" strokeOpacity=".55" strokeWidth="2.2" strokeLinecap="round">
          <path d="M128 444C132 420 140 402 150 388" />
          <path d="M292 444C288 420 280 402 270 388" />
        </g>

        {/* Neck */}
        <path d="M180 320H240V358C228 378 192 378 180 358Z" fill="#e2b38f" />
        <path d="M186 340C198 352 222 352 234 340" fill="none" stroke="#c89270" strokeOpacity=".55" strokeWidth="2.5" />

        {/* Blouse and collar */}
        <path
          d="M176 348L210 432L244 348L258 354L210 468L162 354Z"
          fill="#f7eedf"
        />
        <path
          d="M178 346C184 368 196 386 210 398L202 418L166 358Z"
          fill="#fffaf2"
          stroke="#d9cab7"
          strokeWidth="1.6"
        />
        <path
          d="M242 346C236 368 224 386 210 398L218 418L254 358Z"
          fill="#fffaf2"
          stroke="#d9cab7"
          strokeWidth="1.6"
        />
        <path d="M210 398V460" stroke="#d9cab7" strokeWidth="1.6" />
        <g fill="#c9b59c">
          <circle cx="210" cy="418" r="3.1" />
          <circle cx="210" cy="438" r="3.1" />
        </g>

        {/* Rose brooch */}
        <g transform="translate(270 398)">
          <circle r="14" fill="#b45f3f" />
          <path d="M-6-2c1-8 11-9 14-2 2 6-3 12-9 10-5-1-5-7-2-8 3-2 6 0 6 3" fill="none" stroke="#f0c6b0" strokeWidth="2" strokeLinecap="round" />
          <path d="M-16-5c-5 2-7 7-4 11" fill="none" stroke="#6c8b72" strokeWidth="2.5" strokeLinecap="round" />
          <path d="M14-7c4 2 6 6 4 10" fill="none" stroke="#6c8b72" strokeWidth="2.5" strokeLinecap="round" />
        </g>

        {/* Hair bun behind the head */}
        <g>
          <circle cx="306" cy="140" r="42" fill={`url(#${id}-hair)`} />
          <path
            d="M282 128c11-18 37-20 52-5 12 13 8 35-8 42-16 7-36-3-38-19"
            fill="none"
            stroke="#a8a599"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <path
            d="M293 119c11-7 28-5 36 8"
            fill="none"
            stroke="#f2efe5"
            strokeOpacity=".8"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
          <path
            d="M300 171c8 2 17 0 23-6"
            fill="none"
            stroke="#a8a599"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
        </g>

        {/* Ears and pearl earrings */}
        <ellipse cx="118" cy="247" rx="14" ry="22" fill="#e9bb97" />
        <ellipse cx="304" cy="247" rx="14" ry="22" fill="#e9bb97" />
        <circle cx="118" cy="274" r="5" fill="#fffaf0" stroke="#cdbfae" strokeWidth="1.4" />
        <circle cx="304" cy="274" r="5" fill="#fffaf0" stroke="#cdbfae" strokeWidth="1.4" />

        {/* Face */}
        <path
          d="M116 232C116 158 156 112 211 112C266 112 306 158 306 232C306 298 268 354 211 358C154 354 116 298 116 232Z"
          fill={`url(#${id}-skin)`}
        />

        {/* Cheeks and forehead lines */}
        <ellipse cx="151" cy="284" rx="22" ry="13" fill="#df9a7e" opacity=".34" />
        <ellipse cx="271" cy="284" rx="22" ry="13" fill="#df9a7e" opacity=".34" />
        <g fill="none" stroke="#c18a6c" strokeWidth="2" strokeLinecap="round" opacity=".38">
          <path d="M187 184C200 180 220 180 234 184" />
          <path d="M194 196C205 193 219 193 230 196" />
          <path d="M196 288C188 297 185 304 186 312" />
          <path d="M228 288C236 297 239 304 238 312" />
        </g>

        {/* Silver hair swept back around the face */}
        <path
          d="M112 244C100 166 148 100 214 98C278 98 322 150 310 248C302 202 278 166 238 150C202 160 168 184 140 230C132 240 124 246 112 244Z"
          fill={`url(#${id}-hair)`}
        />
        <path
          d="M112 238C106 270 112 300 128 320C126 292 128 260 138 228Z"
          fill="#d8d5ca"
        />
        <path
          d="M309 238C315 268 310 298 294 318C297 290 294 260 284 226Z"
          fill="#d8d5ca"
        />
        <g fill="none" strokeLinecap="round">
          <path d="M148 156C170 130 198 120 226 120" stroke="#fbf9f2" strokeWidth="3" opacity=".7" />
          <path d="M236 122C264 128 286 148 296 178" stroke="#b4b1a5" strokeWidth="2.5" opacity=".7" />
          <path d="M156 174C178 148 206 138 238 140" stroke="#b4b1a5" strokeWidth="2.5" opacity=".65" />
          <path d="M140 202C150 180 168 162 190 150" stroke="#f7f4ea" strokeWidth="2.5" opacity=".75" />
          <path d="M270 166C282 180 290 196 294 214" stroke="#f7f4ea" strokeWidth="2.5" opacity=".6" />
        </g>

        {/* Eyebrows */}
        <g fill="none" stroke="#8d8c83" strokeWidth="4" strokeLinecap="round">
          <path d="M148 219C164 210 184 209 200 216" />
          <path d="M224 216C240 208 260 210 277 220" />
        </g>

        {/* Eyes */}
        <g>
          <path
            d="M152 243C166 231 188 231 202 243C188 253 166 253 152 243Z"
            fill="#fbf4e8"
            stroke="#3a4b42"
            strokeWidth="2.5"
          />
          <path
            d="M222 243C236 231 258 231 272 243C258 253 236 253 222 243Z"
            fill="#fbf4e8"
            stroke="#3a4b42"
            strokeWidth="2.5"
          />
          <circle cx="174" cy="242" r="5.8" fill="#35473e" />
          <circle cx="245" cy="242" r="5.8" fill="#35473e" />
          <circle cx="172.2" cy="240.2" r="1.7" fill="#fffaf2" />
          <circle cx="243.2" cy="240.2" r="1.7" fill="#fffaf2" />
        </g>

        {/* Round glasses */}
        <g fill="none" stroke="#4a5c50" strokeWidth="3.2">
          <circle cx="177" cy="243" r="31" fill="rgba(255,255,255,0.10)" />
          <circle cx="247" cy="243" r="31" fill="rgba(255,255,255,0.10)" />
          <path d="M208 240C212 236 216 236 218 240" strokeLinecap="round" />
          <path d="M146 240L121 234" strokeLinecap="round" />
          <path d="M278 240L303 234" strokeLinecap="round" />
        </g>
        <g fill="none" stroke="#fffdf8" strokeWidth="2.2" strokeLinecap="round" opacity=".5">
          <path d="M158 228C164 223 172 221 180 222" />
          <path d="M228 228C234 223 242 221 250 222" />
        </g>

        {/* Nose */}
        <path
          d="M212 246C208 264 202 278 206 284C211 290 220 289 226 284"
          fill="none"
          stroke="#b77d5f"
          strokeWidth="3"
          strokeLinecap="round"
        />

        {/* Mouth: gentle smile or speaking shape */}
        {state === "speaking" ? (
          <g>
            <ellipse cx="211" cy="316" rx="15" ry="9" fill="#8f493d" />
            <path
              d="M198 313C206 318 217 318 224 313"
              fill="none"
              stroke="#f5dfd0"
              strokeWidth="2.2"
              strokeLinecap="round"
            />
          </g>
        ) : (
          <path
            d="M187 307C201 320 223 320 237 305"
            fill="none"
            stroke="#984b3f"
            strokeWidth="4"
            strokeLinecap="round"
          />
        )}
        <path
          d="M201 346C208 349 216 349 223 345"
          fill="none"
          stroke="#c48d6f"
          strokeWidth="2"
          strokeLinecap="round"
          opacity=".5"
        />

        {/* Neckline pearls */}
        <g fill="#fffaf0" stroke="#d2c4b2" strokeWidth="1.2">
          <circle cx="190" cy="365" r="4" />
          <circle cx="202" cy="372" r="4" />
          <circle cx="220" cy="372" r="4" />
          <circle cx="232" cy="365" r="4" />
        </g>

        {/* Foreground leaves at the bottom corners */}
        <g fill="#5f8068" opacity=".9">
          <path d="M0 480V436C26 444 46 460 58 480Z" />
          <path d="M420 480V432C392 442 372 458 360 480Z" />
        </g>
      </g>

      {/* Arch outline */}
      <path
        d="M54 480V218C54 114 124 42 210 42s156 72 156 176v262"
        fill="none"
        stroke="#9a6a4f"
        strokeOpacity=".25"
        strokeWidth="2"
      />
    </svg>
  );
}
