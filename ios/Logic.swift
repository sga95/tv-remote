// SPDX-License-Identifier: AGPL-3.0-or-later
// The part of the app that needs no screen: reading the pairing link and comparing the certificate.
// Foundation and CryptoKit only, so SelfTest.swift can run it on the build computer.
import CryptoKit
import Foundation

/// What the app keeps about the remote. The pairing ticket of the link is not in here: it is used once and never stored.
struct Pairing: Codable, Equatable {
    let host: String   // a home-network IPv4 address written as numbers: no name is ever looked up
    let port: Int
    let token: String  // the secret of the plain remote
    let pin: String    // SHA-256 of the server certificate (DER), 64 lowercase hex characters
}

struct PairLink: Equatable {
    let pairing: Pairing
    let admin: String  // the one-time pairing ticket, or the owner secret of an older remote
}

enum Logic {
    private static let shape = try? NSRegularExpression(pattern:
        "^sga95-tvremote://([0-9]{1,3})\\.([0-9]{1,3})\\.([0-9]{1,3})\\.([0-9]{1,3}):([0-9]{1,5})"
        + "/([A-Za-z0-9_-]{8,128})\\?t=([A-Za-z0-9_-]{8,128})&pin=([0-9a-f]{64})$")

    /// The pairing link shown on the owner page: sga95-tvremote://HOST:PORT/TICKET?t=TOKEN&pin=PIN
    /// Accepted only in exactly this shape. Anything else gives nil: there is no "nearly right".
    static func parse(_ text: String) -> PairLink? {
        let whole = NSRange(location: 0, length: (text as NSString).length)
        guard whole.length <= 400, let shape = shape,   // the longest link of this shape has 367 characters
              let m = shape.firstMatch(in: text, options: [], range: whole),
              m.range == whole else { return nil }   // the whole text, not even a line break after it
        func part(_ i: Int) -> String { (text as NSString).substring(with: m.range(at: i)) }
        var n: [Int] = []
        for i in 1...4 {
            let p = part(i)
            guard let v = Int(p), v <= 255, String(v) == p else { return nil }   // 0 to 255, no leading zeros
            n.append(v)
        }
        // Home networks only: 10.x.x.x, 172.16.x.x to 172.31.x.x, 192.168.x.x
        let home = n[0] == 10 || (n[0] == 172 && n[1] >= 16 && n[1] <= 31) || (n[0] == 192 && n[1] == 168)
        guard home, let port = Int(part(5)), port >= 1, port <= 65535, String(port) == part(5) else { return nil }
        let host = n.map(String.init).joined(separator: ".")
        return PairLink(pairing: Pairing(host: host, port: port, token: part(7), pin: part(8)), admin: part(6))
    }

    /// SHA-256 of a certificate in DER form, as 64 lowercase hex characters.
    static func pin(ofDER der: Data) -> String {
        SHA256.hash(data: der).map { String(format: "%02x", $0) }.joined()
    }

    /// https://HOST:PORT/SECRET, built only from parts that passed parse().
    static func url(_ p: Pairing, secret: String) -> URL? {
        URL(string: "https://\(p.host):\(p.port)/\(secret)")
    }

    /// True only for the pairing saved now: same address, port and certificate. Only then may the cookies this phone holds
    /// for that address go out with the link, because whoever wrote the link chose its certificate.
    static func same(_ link: Pairing, as saved: Pairing?) -> Bool {
        guard let saved = saved else { return false }
        return link.host == saved.host && link.port == saved.port && link.pin == saved.pin
    }

    /// True only for addresses of the paired remote. An address on port 443 is written without the port.
    static func isRemote(_ url: URL, _ p: Pairing) -> Bool {
        guard let c = URLComponents(url: url, resolvingAgainstBaseURL: false) else { return false }
        return c.scheme == "https" && c.host == p.host && (c.port ?? 443) == p.port && c.user == nil && c.password == nil
    }
}
