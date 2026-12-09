// SPDX-License-Identifier: AGPL-3.0-or-later
// The opening animation: the icon's TV first looks with an open eye, then closes it, and the light turns from coral
// to jade. Drawn with Core Animation from the same shapes as ios/mkicon.py, in the icon's 1024-point space: no image.
// About 1.6 s, once per start of the app. A tap skips it. With Reduce Motion it is not shown at all.
// The remote loads behind it at the same time, so it never makes the app slower.
import UIKit

final class IntroView: UIView {
    private static let side: CGFloat = 1024
    private let art = CALayer()   // the 1024 x 1024 drawing, scaled to the screen in layoutSubviews
    private let eye = CAShapeLayer()
    private let pupilMask = CAShapeLayer()
    private let led = CAShapeLayer()

    private static func rgb(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat, _ a: CGFloat = 1) -> CGColor {
        UIColor(red: r / 255, green: g / 255, blue: b / 255, alpha: a).cgColor
    }

    /// The eye: k = 0 open, k = 1 closed as in the icon. The upper lid and the lashes are the closed ones mirrored
    /// across y = 506, so closing moves every point in a straight line and Core Animation can draw each step.
    private static func eyePath(_ k: CGFloat) -> CGPath {
        func y(_ closed: CGFloat) -> CGFloat { (1012 - closed) + (2 * closed - 1012) * k }   // mirrored at 0, as is at 1
        let path = CGMutablePath()
        path.move(to: CGPoint(x: 352, y: 506))
        path.addQuadCurve(to: CGPoint(x: 672, y: 506), control: CGPoint(x: 512, y: y(616)))   // upper lid
        path.move(to: CGPoint(x: 352, y: 506))
        path.addQuadCurve(to: CGPoint(x: 672, y: 506), control: CGPoint(x: 512, y: 616))      // lower lid
        for (bx, by, tx, ty) in [(390, 546, 362, 594), (450, 572, 438, 626), (512, 580, 512, 636),
                                 (574, 572, 586, 626), (634, 546, 662, 594)] as [(CGFloat, CGFloat, CGFloat, CGFloat)] {
            path.move(to: CGPoint(x: bx, y: y(by)))
            path.addLine(to: CGPoint(x: tx, y: y(ty)))
        }
        return path
    }

    /// The opening between the lids: the pupil shows only inside it, so the closing lid covers it.
    private static func openingPath(_ k: CGFloat) -> CGPath {
        let path = CGMutablePath()
        path.move(to: CGPoint(x: 352, y: 506))
        path.addQuadCurve(to: CGPoint(x: 672, y: 506), control: CGPoint(x: 512, y: 396 + 220 * k))
        path.addQuadCurve(to: CGPoint(x: 352, y: 506), control: CGPoint(x: 512, y: 616))
        path.closeSubpath()
        return path
    }

    init(background: UIColor) {
        super.init(frame: .zero)
        backgroundColor = background
        art.bounds = CGRect(x: 0, y: 0, width: Self.side, height: Self.side)
        layer.addSublayer(art)

        let glow = CAGradientLayer()   // the violet halo behind the TV
        glow.type = .radial
        glow.frame = art.bounds
        glow.colors = [Self.rgb(139, 92, 246, 0.45), Self.rgb(139, 92, 246, 0)]
        glow.startPoint = CGPoint(x: 0.5, y: 563 / Self.side)
        glow.endPoint = CGPoint(x: 0.5 + 563 / Self.side, y: 563 / Self.side + 563 / Self.side)
        art.addSublayer(glow)

        let screen = CAShapeLayer()   // the dark inside of the TV
        screen.path = UIBezierPath(roundedRect: CGRect(x: 213, y: 317, width: 598, height: 406), cornerRadius: 93).cgPath
        screen.fillColor = Self.rgb(15, 16, 22)
        art.addSublayer(screen)

        // Frame, antennas and stand: one diagonal gradient from light lilac to violet, cut out by their shapes.
        let violet = CAGradientLayer()
        violet.frame = art.bounds
        violet.colors = [Self.rgb(212, 196, 255), Self.rgb(139, 92, 246)]
        violet.startPoint = CGPoint(x: 196 / Self.side, y: 196 / Self.side)
        violet.endPoint = CGPoint(x: 816 / Self.side, y: 816 / Self.side)
        let cut = CALayer()
        cut.frame = art.bounds
        let frame = CAShapeLayer()
        frame.path = UIBezierPath(roundedRect: CGRect(x: 196, y: 300, width: 632, height: 440), cornerRadius: 110).cgPath
        frame.fillColor = nil
        frame.strokeColor = UIColor.black.cgColor
        frame.lineWidth = 34
        let antennas = CAShapeLayer()
        let lines = CGMutablePath()
        lines.move(to: CGPoint(x: 440, y: 300))
        lines.addLine(to: CGPoint(x: 372, y: 206))
        lines.move(to: CGPoint(x: 584, y: 300))
        lines.addLine(to: CGPoint(x: 652, y: 206))
        antennas.path = lines
        antennas.strokeColor = UIColor.black.cgColor
        antennas.lineWidth = 30
        antennas.lineCap = .round
        let stand = CAShapeLayer()
        stand.path = UIBezierPath(roundedRect: CGRect(x: 452, y: 772, width: 120, height: 22), cornerRadius: 11).cgPath
        stand.fillColor = UIColor.black.cgColor
        [frame, antennas, stand].forEach { cut.addSublayer($0) }
        violet.mask = cut
        art.addSublayer(violet)

        let pupil = CAShapeLayer()   // a white pupil, seen through the opening between the lids
        pupil.path = UIBezierPath(ovalIn: CGRect(x: 472, y: 466, width: 80, height: 80)).cgPath
        pupil.fillColor = Self.rgb(236, 236, 242)
        pupilMask.path = Self.openingPath(1)
        pupil.mask = pupilMask
        art.addSublayer(pupil)

        eye.path = Self.eyePath(1)
        eye.fillColor = nil
        eye.strokeColor = Self.rgb(236, 236, 242)
        eye.lineWidth = 32
        eye.lineCap = .round
        eye.lineJoin = .round
        art.addSublayer(eye)

        led.path = UIBezierPath(ovalIn: CGRect(x: 747, y: 677, width: 26, height: 26)).cgPath
        led.fillColor = Self.rgb(63, 224, 163)
        art.addSublayer(led)
        [screen, frame, antennas, stand, pupil, pupilMask, eye, led].forEach { $0.frame = art.bounds }   // one shared space

        addGestureRecognizer(UITapGestureRecognizer(target: self, action: #selector(skip)))
        isAccessibilityElement = false   // only a picture: VoiceOver goes straight to the remote
    }

    required init?(coder: NSCoder) { nil }

    override func layoutSubviews() {
        super.layoutSubviews()
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        art.position = CGPoint(x: bounds.midX, y: bounds.midY)
        let scale = min(bounds.width, bounds.height) * 0.7 / Self.side
        art.setAffineTransform(CGAffineTransform(scaleX: scale, y: scale))
        CATransaction.commit()
    }

    /// Hold the open eye, close it, hold, then fade away and leave.
    func play() {
        let now = CACurrentMediaTime()
        func change(_ target: CALayer, _ key: String, from: Any, to: Any, at: CFTimeInterval, for length: CFTimeInterval) {
            let step = CABasicAnimation(keyPath: key)
            step.fromValue = from
            step.toValue = to
            step.beginTime = now + at
            step.duration = length
            step.timingFunction = CAMediaTimingFunction(name: .easeInEaseOut)
            step.fillMode = .backwards   // shows the "from" value until it starts
            target.add(step, forKey: key)
        }
        // The layers already hold the closed values: each animation runs from the open ones to them.
        change(eye, "path", from: Self.eyePath(0), to: Self.eyePath(1), at: 0.45, for: 0.4)
        change(pupilMask, "path", from: Self.openingPath(0), to: Self.openingPath(1), at: 0.45, for: 0.4)
        change(led, "fillColor", from: Self.rgb(255, 92, 122), to: Self.rgb(63, 224, 163), at: 0.8, for: 0.15)
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.25) { [weak self] in self?.skip() }
    }

    @objc private func skip() {
        guard isUserInteractionEnabled else { return }   // a tap and the timer: only the first one counts
        isUserInteractionEnabled = false
        UIView.animate(withDuration: 0.35, animations: {
            self.alpha = 0
        }, completion: { _ in self.removeFromSuperview() })
    }
}
