// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.sga95.tvremote;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The pairing link shown on the owner page of the remote:
 * sga95-tvremote://HOST:PORT/TICKET?t=TOKEN&pin=PIN
 * TICKET is a one-time pairing ticket; an older remote puts its owner secret in that place.
 *
 * Plain Java, no Android class, so LinkTest can run it on any computer.
 * A link is accepted only in exactly this shape. Anything else gives null: there is no "nearly right".
 */
final class Link {
    final String host;   // a home-network IPv4 address written as numbers: no name is ever looked up
    final int port;
    final String admin;  // the pairing ticket (or the owner secret of an older remote): used once to pair, never stored
    final String token;  // the secret of the plain remote
    final String pin;    // SHA-256 of the server certificate (DER), 64 lowercase hex characters

    // [0-9] and not \d: on Android \d also takes the digits of other scripts.
    static final String SHAPE_TEXT =   // read by LinkTest too
            "sga95-tvremote://([0-9]{1,3})\\.([0-9]{1,3})\\.([0-9]{1,3})\\.([0-9]{1,3}):([0-9]{1,5})"
            + "/([A-Za-z0-9_-]{8,128})\\?t=([A-Za-z0-9_-]{8,128})&pin=([0-9a-f]{64})";
    private static final Pattern SHAPE = Pattern.compile(SHAPE_TEXT);

    private Link(String host, int port, String admin, String token, String pin) {
        this.host = host;
        this.port = port;
        this.admin = admin;
        this.token = token;
        this.pin = pin;
    }

    static Link parse(String text) {
        if (text == null || text.length() > 400) {   // the longest link of this shape has 367 characters
            return null;
        }
        Matcher m = SHAPE.matcher(text);
        if (!m.matches()) {
            return null;
        }
        int[] n = new int[4];
        for (int i = 0; i < 4; i++) {
            String part = m.group(i + 1);
            n[i] = Integer.parseInt(part);
            if (n[i] > 255 || (part.length() > 1 && part.charAt(0) == '0')) {
                return null;   // 0 to 255, written without leading zeros
            }
        }
        // Home networks only: 10.x.x.x, 172.16.x.x to 172.31.x.x, 192.168.x.x
        boolean home = n[0] == 10 || (n[0] == 172 && n[1] >= 16 && n[1] <= 31) || (n[0] == 192 && n[1] == 168);
        int port = Integer.parseInt(m.group(5));
        if (!home || port < 1 || port > 65535 || m.group(5).charAt(0) == '0') {
            return null;
        }
        return new Link(n[0] + "." + n[1] + "." + n[2] + "." + n[3], port, m.group(6), m.group(7), m.group(8));
    }

    /**
     * True only for the pairing saved now: same address, port and certificate. Only then may the cookies this phone
     * holds for that address go out with the link, because whoever wrote the link chose its certificate.
     */
    boolean sameAs(String savedHost, int savedPort, String savedPin) {
        return host.equals(savedHost) && port == savedPort && pin.equals(savedPin);
    }
}
