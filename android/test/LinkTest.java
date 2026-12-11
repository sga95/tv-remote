// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.sga95.tvremote;

import java.util.regex.Pattern;

/** Self-check for Link. Run by build.sh with plain java: no test library. The addresses are examples. */
final class LinkTest {
    private static final String A = "AAAAAAAAAAAAAAAAAAAAAA", T = "TTTTTTTTTTTTTTTT_-tttt";
    private static final String P = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef";

    private static void no(String link) {
        if (Link.parse(link) != null) {
            throw new AssertionError("accepted: " + link);
        }
    }

    public static void main(String[] args) {
        String good = "sga95-tvremote://192.168.1.20:8765/" + A + "?t=" + T + "&pin=" + P;
        Link l = Link.parse(good);
        if (l == null || !l.host.equals("192.168.1.20") || l.port != 8765 || !l.admin.equals(A) || !l.token.equals(T) || !l.pin.equals(P)) {
            throw new AssertionError("a good link was refused or misread");
        }
        if (Link.parse(good.replace("192.168.1.20", "10.0.0.7")) == null || Link.parse(good.replace("192.168.1.20", "172.31.255.1")) == null) {
            throw new AssertionError("a home-network address was refused");
        }
        no(null);
        no("");
        no(good.replace("tvremote", "https"));
        no(good.replace("sga95-tvremote", "tvremote"));          // the plain name belongs to another app
        no(good.replace("192.168.1.20", "8.8.8.8"));             // not a home network
        no(good.replace("192.168.1.20", "172.32.0.1"));
        no(good.replace("192.168.1.20", "192.168.1.256"));
        no(good.replace("192.168.1.20", "192.168.01.20"));
        no(good.replace("192.168.1.20", "example.org"));         // names are never looked up
        no(good.replace("192.168.1.20", "user@192.168.1.20"));
        no(good.replace(":8765", ":0"));
        no(good.replace(":8765", ":65536"));
        no(good.replace(":8765", ""));
        no(good.replace(A, "short"));
        no(good.replace(A, A + "/x"));
        no(good.replace(P, P.toUpperCase()));
        no(good.replace(P, P.substring(1)));
        no(good + "&x=1");
        no(good + "#x");
        no(good + "\n");
        no(good.replace(A, A + "%41"));
        no(" " + good);
        no(good.replace("?t=", "?pin=" + P + "&t="));
        String otherDigits = good.replace("192.168.1.20", "192.168.1.\u0662\u0660");   // digits of another script
        no(otherDigits);
        no(good.replace(":8765", ":\u0668\u0667\u0666\u0665"));
        // On the computer that runs this check \d is ASCII only, so the two lines above pass with \d as well. On Android
        // \d takes every script. The pattern is read once more the way Android reads it, and must still refuse them.
        Pattern asAndroid = Pattern.compile(Link.SHAPE_TEXT, Pattern.UNICODE_CHARACTER_CLASS);
        if (!asAndroid.matcher(good).matches()) {
            throw new AssertionError("the pattern read the Android way refuses a good link");
        }
        String[] others = {
            good.replace("192.168.1.20", "\u0661\u0669\u0662.168.1.20"),
            good.replace("192.168.1.20", "192.\u0661\u0666\u0668.1.20"),
            good.replace("192.168.1.20", "192.168.\u0661.20"),
            otherDigits,
            good.replace(":8765", ":\u0668\u0667\u0666\u0665"),
            good.replace(P, "\u0660" + P.substring(1)),
            good.replace(A, "\u00e9" + A.substring(1)),
            good.replace(T, "\u00e9" + T.substring(1)),
        };
        for (String other : others) {
            if (asAndroid.matcher(other).matches()) {
                throw new AssertionError("the pattern takes characters of another script on Android");
            }
        }
        String longest = "sga95-tvremote://192.168.100.200:65535/" + "A".repeat(128) + "?t=" + "T".repeat(128) + "&pin=" + P;
        if (longest.length() != 367 || Link.parse(longest) == null) {
            throw new AssertionError("the longest link of the right shape was refused");
        }
        // The cookies of an address go out with a link only when it is for exactly the pairing saved now.
        if (!l.sameAs("192.168.1.20", 8765, P)) {
            throw new AssertionError("the pairing saved now was taken for another");
        }
        String otherPin = "f" + P.substring(1);
        if (l.sameAs(null, 0, null) || l.sameAs("192.168.1.21", 8765, P) || l.sameAs("192.168.1.20", 8766, P)
                || l.sameAs("192.168.1.20", 8765, otherPin) || l.sameAs("192.168.1.20", 8765, null)) {
            throw new AssertionError("a link for another address, port or certificate would get the saved cookies");
        }
        System.out.println("LinkTest: all checks passed");
    }
}
