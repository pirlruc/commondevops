// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "IosFixture",
    platforms: [.iOS(.v17)],
    products: [
        .library(name: "IosFixture", targets: ["IosFixture"]),
    ],
    targets: [
        .target(name: "IosFixture"),
    ]
)
