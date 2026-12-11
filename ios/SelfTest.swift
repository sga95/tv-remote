// SPDX-License-Identifier: AGPL-3.0-or-later
// Self-check for Logic.swift. build.sh compiles it for the build computer and runs it: no test library.
// The addresses and secrets are examples.
import Foundation

@main
enum SelfTest {
    static func main() {
        var failed = 0
        func check(_ ok: Bool, _ name: String) {
            if !ok { failed += 1; print("FAIL:", name) }
        }
        let a = "AAAAAAAAAAAAAAAAAAAAAA", t = "TTTTTTTTTTTTTTTT_-tttt"
        let p = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
        let good = "sga95-tvremote://192.168.1.20:8765/\(a)?t=\(t)&pin=\(p)"
        let want = PairLink(pairing: Pairing(host: "192.168.1.20", port: 8765, token: t, pin: p), admin: a)
        check(Logic.parse(good) == want, "a good link is read")
        check(Logic.parse(good.replacingOccurrences(of: "192.168.1.20", with: "10.0.0.7")) != nil, "10.x is a home network")
        check(Logic.parse(good.replacingOccurrences(of: "192.168.1.20", with: "172.31.255.1")) != nil, "172.31.x is a home network")
        let bad: [(String, String)] = [
            ("", "empty"),
            (good.replacingOccurrences(of: "tvremote", with: "https"), "other scheme"),
            (good.replacingOccurrences(of: "sga95-tvremote", with: "tvremote"), "the plain name belongs to another app"),
            (good.replacingOccurrences(of: "192.168.1.20", with: "8.8.8.8"), "not a home network"),
            (good.replacingOccurrences(of: "192.168.1.20", with: "172.32.0.1"), "172.32 is not a home network"),
            (good.replacingOccurrences(of: "192.168.1.20", with: "192.168.1.256"), "number above 255"),
            (good.replacingOccurrences(of: "192.168.1.20", with: "192.168.01.20"), "leading zero"),
            (good.replacingOccurrences(of: "192.168.1.20", with: "example.org"), "a name"),
            (good.replacingOccurrences(of: "192.168.1.20", with: "user@192.168.1.20"), "user part"),
            (good.replacingOccurrences(of: ":8765", with: ":0"), "port 0"),
            (good.replacingOccurrences(of: ":8765", with: ":65536"), "port too high"),
            (good.replacingOccurrences(of: ":8765", with: ""), "no port"),
            (good.replacingOccurrences(of: a, with: "short"), "short secret"),
            (good.replacingOccurrences(of: a, with: a + "/x"), "longer path"),
            (good.replacingOccurrences(of: a, with: a + "%41"), "percent sign"),
            (good.replacingOccurrences(of: p, with: p.uppercased()), "upper-case pin"),
            (good.replacingOccurrences(of: p, with: String(p.dropFirst())), "short pin"),
            (good + "&x=1", "third value"),
            (good + "#x", "fragment"),
            (good + "\n", "line break at the end"),
            (" " + good, "space in front"),
            (good.replacingOccurrences(of: "192.168.1.20", with: "192.168.1.\u{0662}\u{0660}"), "digits of another script"),
        ]
        for (link, name) in bad {
            check(Logic.parse(link) == nil, "refused: " + name)
        }
        let longest = "sga95-tvremote://192.168.100.200:65535/" + String(repeating: "A", count: 128)
            + "?t=" + String(repeating: "T", count: 128) + "&pin=" + p
        check(longest.count == 367 && Logic.parse(longest) != nil, "the longest link of the right shape is read")
        // Published test vector: SHA-256 of the three bytes "abc".
        check(Logic.pin(ofDER: Data("abc".utf8)) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", "sha256 known answer")
        let pairing = want.pairing
        check(Logic.url(pairing, secret: t)?.absoluteString == "https://192.168.1.20:8765/" + t, "address of the remote")
        check(Logic.isRemote(URL(string: "https://192.168.1.20:8765/x/vol")!, pairing), "the remote is the remote")
        check(!Logic.isRemote(URL(string: "http://192.168.1.20:8765/x")!, pairing), "plain http is not")
        check(!Logic.isRemote(URL(string: "https://192.168.1.20:8766/x")!, pairing), "another port is not")
        check(!Logic.isRemote(URL(string: "https://192.168.1.21:8765/x")!, pairing), "another address is not")
        check(!Logic.isRemote(URL(string: "https://u@192.168.1.20:8765/x")!, pairing), "a user part is not")
        check(!Logic.isRemote(URL(string: "https://192.168.1.20/x")!, pairing), "no port means 443, not the remote's port")
        let on443 = Pairing(host: "192.168.1.20", port: 443, token: t, pin: p)
        check(Logic.isRemote(URL(string: "https://192.168.1.20/x")!, on443), "a remote on port 443, written without the port")
        check(Logic.isRemote(URL(string: "https://192.168.1.20:443/x")!, on443), "a remote on port 443, written with the port")
        // The cookies of an address go out with a link only when it is for exactly the pairing saved now.
        check(Logic.same(pairing, as: pairing), "the pairing saved now keeps its cookies")
        check(Logic.same(pairing, as: Pairing(host: "192.168.1.20", port: 8765, token: a, pin: p)), "a new secret, same remote")
        check(!Logic.same(pairing, as: nil), "nothing saved: the cookies of that address go")
        check(!Logic.same(pairing, as: Pairing(host: "192.168.1.21", port: 8765, token: t, pin: p)), "another address")
        check(!Logic.same(pairing, as: Pairing(host: "192.168.1.20", port: 8766, token: t, pin: p)), "another port")
        check(!Logic.same(pairing, as: Pairing(host: "192.168.1.20", port: 8765, token: t, pin: "f" + String(p.dropFirst()))),
              "another certificate")
        if failed > 0 { exit(1) }
        print("SelfTest: all checks passed")
    }
}
